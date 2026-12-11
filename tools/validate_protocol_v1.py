"""Offline protocol v1 candidate validation; does not render or execute input."""
import json
import math
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas/protocol-v1.schema.json"


class ProtocolError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ProtocolError(message)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key: " + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ProtocolError("nonfinite JSON constant: " + value)


def load_json(raw, *, max_bytes=2_000_000, max_depth=64):
    # Development guardrails only; R04 will establish runtime policy.
    require(len(raw) <= max_bytes, "document byte limit")
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                          parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ProtocolError("malformed JSON") from exc
    stack = [(data, 0)]
    while stack:
        value, depth = stack.pop()
        require(depth <= max_depth, "document depth limit")
        if isinstance(value, float):
            require(math.isfinite(value), "nonfinite number")
        if isinstance(value, dict):
            stack.extend((item, depth + 1) for item in value.values())
        elif isinstance(value, list):
            stack.extend((item, depth + 1) for item in value)
    return data


def index(items, key="id"):
    result = {item[key]: item for item in items}
    require(len(result) == len(items), "duplicate " + key)
    return result


def acyclic(edges):
    # Iterative topological check, independent of input nesting depth.
    nodes = set(edges)
    for targets in edges.values():
        nodes.update(targets)
    degrees = dict.fromkeys(nodes, 0)
    for targets in edges.values():
        for target in targets:
            degrees[target] += 1
    queue = [node for node, degree in degrees.items() if degree == 0]
    seen = 0
    while queue:
        node = queue.pop()
        seen += 1
        for target in edges.get(node, ()):
            degrees[target] -= 1
            if degrees[target] == 0:
                queue.append(target)
    require(seen == len(nodes), "cyclic object dependency")


def validate_scene(scene):
    objects = index(scene["objects"])
    variables = index(scene["variables"])
    require(not (objects.keys() & variables.keys()), "ambiguous object/variable ID")
    require("camera" not in objects and "camera" not in variables, "reserved camera ID")
    index(scene["events"])
    duration = scene["duration_frames"]
    edges, parents, relation_writers, intervals = {}, {}, set(), {}
    for var in variables.values():
        require(var["min"] <= var["initial"] <= var["max"], "variable bounds")
    for oid, item in objects.items():
        if item["type"] == "axes":
            for axis in ("x", "y"):
                require(item[axis]["min"] < item[axis]["max"], "axis bounds")
        if item["type"] == "group":
            for child in item["children"]:
                require(child in objects, "unknown group child")
                require(child not in parents, "multiple group parents")
                parents[child] = oid
                edges.setdefault(oid, []).append(child)
    for rel in scene["relations"]:
        if rel["type"] == "orbit":
            target, source, variable = rel["child"], rel["center"], rel["angle_var"]
        else:
            target, source, variable = rel["target"], rel["path_id"], rel["progress_var"]
            require(source in objects and objects[source]["type"] in ("line", "polyline", "curve"), "invalid path object")
            require(variable in variables and 0 <= variables[variable]["min"] <= variables[variable]["max"] <= 1, "path progress bounds")
        require(target in objects and source in objects and variable in variables, "unknown relation reference")
        require(target not in relation_writers, "conflicting relation writer")
        relation_writers.add(target)
        edges.setdefault(source, []).append(target)
    acyclic(edges)

    def check_span(item):
        require(0 <= item["start_frame"] < item["end_frame"] <= duration, "invalid frame span")

    properties = {"create": ("visibility",), "fade": ("visibility",),
                  "move": ("position",), "rotate": ("rotation",),
                  "scale": ("scale",), "style": ("style",),
                  "morph": ("position", "rotation", "scale", "style", "visibility", "geometry"),
                  "animate_variable": ("value",), "camera_pan": ("position",),
                  "camera_zoom": ("zoom",)}
    for event in scene["events"]:
        check_span(event)
        op, target, params = event["op"], event["target_id"], event["params"]
        if op == "animate_variable":
            require(target in variables, "unknown variable target")
            var = variables[target]
            require(all(var["min"] <= params[k] <= var["max"] for k in ("from", "to")), "event variable bounds")
        elif op.startswith("camera_"):
            require(target == "camera", "invalid camera target")
        else:
            require(target in objects, "unknown event target")
        if op == "morph":
            require(params["to_object_id"] in objects and params["to_object_id"] != target, "invalid morph destination")
        for prop in properties[op]:
            require(not (target in relation_writers and prop == "position"), "event conflicts with relation")
            intervals.setdefault((target, prop), []).append((event["start_frame"], event["end_frame"]))
    for spans in intervals.values():
        spans.sort()
        require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "conflicting event writes")
    for motion in scene["expected_motion"]:
        check_span(motion)
        require(motion["object_id"] in objects, "unknown expected motion object")


def validate_job(raw):
    job = load_json(raw)
    schema = load_json(SCHEMA.read_bytes())
    Draft202012Validator.check_schema(schema)
    errors = Draft202012Validator(schema).iter_errors(job)
    error = next(errors, None)
    if error is not None:
        raise ProtocolError("schema violation at " + "/".join(map(str, error.absolute_path)))
    index(job["scenes"], "scene_id")
    index(job["asset_manifest"], "asset_id")
    total = sum(scene["duration_frames"] for scene in job["scenes"])
    require(450 <= total <= 600 or 1800 <= total <= 2400, "unsupported frame total")
    for scene in job["scenes"]:
        validate_scene(scene)
    return job
