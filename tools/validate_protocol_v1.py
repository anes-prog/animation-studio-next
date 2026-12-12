"""Offline protocol v1 candidate validation; does not render or execute input."""
import json
import math
import hashlib
import re
from dataclasses import dataclass
from typing import Any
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
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProtocolError("malformed JSON") from exc
    stack = [(data, 0)]
    while stack:
        value, depth = stack.pop()
        require(depth <= max_depth, "document depth limit")
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            require(abs(value) <= 2**53 - 1, "numeric range")
            if isinstance(value, float):
                require(math.isfinite(value), "nonfinite number")
        if isinstance(value, str):
            require(not any(0xD800 <= ord(ch) <= 0xDFFF for ch in value), "invalid Unicode scalar")
        if isinstance(value, dict):
            stack.extend((item, depth + 1) for item in (*value.keys(), *value.values()))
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
            require(target == "camera" and scene["camera"]["type"] == "animated", "invalid camera target")
        else:
            require(target in objects, "unknown event target")
        if op == "morph":
            require(params["to_object_id"] in objects and params["to_object_id"] != target, "invalid morph destination")
        for prop in properties[op]:
            require(not (target in relation_writers and prop == "position"), "event conflicts with relation")
            intervals.setdefault((target, prop), []).append((event["start_frame"], event["end_frame"]))
    # For v1, reject simultaneous parent/descendant transform writes conservatively.
    transforms = {"position", "rotation", "scale", "geometry", "visibility"}
    for (target, prop), spans in intervals.items():
        if prop not in transforms:
            continue
        parent = parents.get(target)
        while parent is not None:
            for ancestor_prop in transforms:
                for a in spans:
                    for b in intervals.get((parent, ancestor_prop), ()):
                        require(a[1] <= b[0] or b[1] <= a[0], "group transform conflict")
            parent = parents.get(parent)
    for spans in intervals.values():
        spans.sort()
        require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "conflicting event writes")
    for motion in scene["expected_motion"]:
        check_span(motion)
        require(motion["object_id"] in objects, "unknown expected motion object")
        item = objects[motion["object_id"]]
        if item.get("opacity", 1) == 0:
            require(any(e["target_id"] == item["id"] and e["op"] == "fade" and e["params"]["to"] > 0 and e["start_frame"] < motion["end_frame"] for e in scene["events"]), "invisible expected motion object")


def validate_shape(data, kind="job"):
    schema = load_json(SCHEMA.read_bytes())
    require(kind in ("job", "budget", "worker_input", "worker_result", "error"), "unknown envelope")
    schema["$ref"] = "#/$defs/" + kind
    Draft202012Validator.check_schema(schema)
    error = next(Draft202012Validator(schema).iter_errors(data), None)
    if error is not None:
        raise ProtocolError("schema violation at " + "/".join(map(str, error.absolute_path)))


def safe_relative(path):
    # Portable lexical check only; workers must resolve beneath trusted root
    # and use race-safe file opens. No filesystem I/O here.
    require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*(/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*", path) is not None, "invalid relative path")
    for part in path.split("/"):
        stem = part.split(".")[0].upper()
        require(not part.endswith(".") and stem not in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}, "unsafe portable path")


def validate_assets(job):
    assets = index(job["asset_manifest"], "asset_id")
    paths = set()
    for asset in assets.values():
        path = asset["relative_path"]
        safe_relative(path)
        require(path.casefold() not in paths, "colliding asset path")
        paths.add(path.casefold())
        if asset["review_status"] == "approved":
            require("approval_evidence_id" in asset, "missing asset approval evidence")
    for scene in job["scenes"]:
        for item in scene["objects"]:
            if item["type"] == "text":
                font = assets.get(item["font_id"])
                require(font is not None and font["kind"] == "font" and font["media_type"] in ("font/ttf", "font/otf"), "unknown font asset")
    return assets


def validate_timeline(job, assets, total):
    narration = index(job["narration"], "segment_id")
    manifests = index(job["tts_manifests"], "segment_id")
    timeline = job["timeline"]
    if job["audio_mode"] == "silent":
        require(job["mode"] == "fixture" and job["job_kind"] == "pilot" and not narration and not manifests and timeline is None, "silent only allowed for explicit pilot fixture")
        return
    require(timeline is not None and narration and narration.keys() == manifests.keys(), "missing narration/timing")
    scenes = index(job["scenes"], "scene_id")
    words, offsets, word_text = [], {}, {}
    require(timeline["total_frames"] == total and timeline["total_samples"] == total * 1600, "master sample grid")
    require(timeline["source_sample_count"] + timeline["pad_samples"] == timeline["total_samples"], "master sample padding")
    cursor = 0
    for scene, span in zip(job["scenes"], timeline["scene_spans"], strict=False):
        end = cursor + scene["duration_frames"]
        require(span == dict(scene_id=scene["scene_id"], start_frame=cursor, end_frame=end, start_sample=cursor*1600, end_sample=end*1600), "scene span mismatch")
        cursor = end
    require(len(timeline["scene_spans"]) == len(scenes) and cursor == total, "scene span coverage")
    scene_spans = index(timeline["scene_spans"], "scene_id")
    spans = index(timeline["segment_spans"], "segment_id")
    require(list(spans) == list(narration), "segment order/coverage")
    previous = 0
    for sid, item in narration.items():
        manifest = manifests[sid]
        span = spans[sid]
        require(item["scene_id"] in scenes, "unknown narration scene")
        scene = scene_spans[item["scene_id"]]
        require(set(item["claim_ids"]) <= set(scenes[item["scene_id"]]["claim_ids"]), "unknown narration claim")
        require(manifest["text_sha256"] == hashlib.sha256(item["text"].encode("utf-8")).hexdigest(), "narration text hash")
        require(scene["start_sample"] <= span["start_sample"] < span["end_sample"] <= scene["end_sample"], "segment outside scene")
        require(previous <= span["start_sample"] and span["end_sample"] <= timeline["source_sample_count"] and span["end_sample"] - span["start_sample"] == manifest["sample_count"], "segment sample span")
        previous = span["end_sample"]
        wav = assets.get(manifest["wav_asset_id"])
        require(wav is not None and wav["kind"] == "audio" and wav["media_type"] == "audio/wav" and wav["sha256"] == manifest["wav_sha256"], "unknown or mismatched WAV")
        require([w["word_id"] for w in manifest["word_intervals"]] == item["word_ids"], "word coverage")
        tokens = item["text"].split()
        require(len(tokens) == len(item["word_ids"]), "narration token coverage")
        word_text.update(zip(item["word_ids"], tokens))
        last = 0
        for w in manifest["word_intervals"]:
            require(last <= w["start_sample"] < w["end_sample"] <= manifest["sample_count"], "word interval overlap or bounds")
            last = w["end_sample"]
            require(w["word_id"] not in offsets, "duplicate global word ID")
            words.append(w["word_id"])
            offsets[w["word_id"]] = (span["start_sample"] + w["start_sample"], span["start_sample"] + w["end_sample"])
    covered = []
    last = 0
    for cap in timeline["captions"]:
        require(last <= cap["start_sample"] < cap["end_sample"] <= timeline["source_sample_count"], "caption span")
        last = cap["end_sample"]
        require(0 <= cap["start_frame"] < cap["end_frame"] <= total, "caption frame span")
        require(cap["start_frame"] == (cap["start_sample"] + 800)//1600 and cap["end_frame"] == (cap["end_sample"] + 800)//1600, "caption rounding")
        x1,y1,x2,y2 = cap["bounds_px"]
        require(0 <= x1 < x2 <= 1080 and 0 <= y1 < y2 <= 1920, "caption bounds")
        require(len(cap["text"].splitlines()) <= 2, "caption line count")
        require(all(w in word_text for w in cap["word_ids"]), "unknown caption word")
        require(" ".join(cap["text"].split()) == " ".join(word_text[w] for w in cap["word_ids"]), "caption text mismatch")
        for word in cap["word_ids"]:
            require(word in offsets and cap["start_sample"] <= offsets[word][0] < offsets[word][1] <= cap["end_sample"], "caption word outside span")
            covered.append(word)
    require(covered == words, "caption word order or coverage")


def validate_job(raw):
    job = load_json(raw)
    validate_shape(job)
    index(job["scenes"], "scene_id")
    assets = validate_assets(job)
    total = sum(scene["duration_frames"] for scene in job["scenes"])
    require((job["job_kind"] == "pilot" and 450 <= total <= 600) or (job["job_kind"] == "final" and 1800 <= total <= 2400), "unsupported frame total for job kind")
    for scene in job["scenes"]:
        validate_scene(scene)
    validate_timeline(job, assets, total)
    return job


def validate_envelope(raw, kind):
    data = load_json(raw)
    validate_shape(data, kind)
    if kind == "error":
        safe_relative(data["evidence_path"])
    if kind == "worker_result":
        paths = set()
        index(data["gates"], "gate_id")
        for artifact in data["artifacts"]:
            safe_relative(artifact["relative_path"])
            path = artifact["relative_path"].casefold()
            require(path not in paths, "duplicate output path")
            paths.add(path)
        if data["status"] == "succeeded":
            require(data["error"] is None and data["frame_count"] and data["artifacts"], "incomplete success result")
        else:
            require(data["error"] is not None, "missing worker error")
            safe_relative(data["error"]["evidence_path"])
    return data


def normalize_job(job):
    # Never mutate caller data. Schema defaults become explicit before hashing.
    data = json.loads(json.dumps(job, ensure_ascii=False, allow_nan=False))
    for scene in data["scenes"]:
        for item in scene["objects"]:
            for key, default in (("rotation_rad", 0), ("scale", 1), ("opacity", 1), ("z_index", 0), ("style", {})):
                item.setdefault(key, default)
        scene["camera"].setdefault("position", [0, 0])
        scene["camera"].setdefault("zoom", 1)
    return data


def canonical_value(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, list):
        return [canonical_value(v) for v in value]
    if isinstance(value, dict):
        return {k: canonical_value(v) for k, v in value.items()}
    return value


def canonical_job_bytes(raw):
    return json.dumps(canonical_value(normalize_job(validate_job(raw))), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


@dataclass(frozen=True)
class ResolvedJob:
    """Typed immutable validated job handle. Canonical data is exposed by copy."""
    job_id: str
    scene_ids: tuple[str, ...]
    total_frames: int
    canonical_bytes: bytes
    sha256: str

    @classmethod
    def parse(cls, raw: bytes) -> "ResolvedJob":
        canonical = canonical_job_bytes(raw)
        job = load_json(canonical)
        return cls(job["job_id"], tuple(s["scene_id"] for s in job["scenes"]), sum(s["duration_frames"] for s in job["scenes"]), canonical, hashlib.sha256(canonical).hexdigest())

    def as_dict(self) -> dict[str, Any]:
        return load_json(self.canonical_bytes)
