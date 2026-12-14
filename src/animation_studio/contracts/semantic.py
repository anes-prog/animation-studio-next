"""N01.02: strict, read-only validation layered on the frozen v1 contract."""
from dataclasses import dataclass
from importlib.resources import files
import json
import math
import re
from typing import Any

from jsonschema import Draft202012Validator
from .._protocol.tools import validate_protocol_v1 as ref


class ValidationError(ValueError):
    def __init__(self, code: int, reason: str, pointer: str = ""):
        self.code = code
        self.reason = reason
        self.pointer = pointer
        super().__init__(reason)


def need(condition, reason, pointer="", code=2):
    if not condition:
        raise ValidationError(code, reason, pointer)


def resource(name):
    return json.loads(files(__package__).joinpath(name).read_text(encoding="utf-8"))


EXTENDED_BUDGET_ID="pilot_math_2d_extended_v1"
EXTENDED_MAX_FRAMES=620

def budget_for(budget_id):
    """Explicit synthetic development extension; original budget stays intact."""
    budget=resource("budgets.example.json")["budget"]
    if budget_id==EXTENDED_BUDGET_ID:
        return {**budget,"budget_id":EXTENDED_BUDGET_ID,"max_frames":EXTENDED_MAX_FRAMES}
    return budget

def extended_job(data):
    """Apply all frozen v1 checks, with only the scoped pilot duration exception."""
    ref.validate_shape(data)
    ref.require(data["project_id"]=="synthetic" and data["mode"]=="fixture"
                and data["job_kind"]=="pilot" and data["audio_mode"]=="silent"
                and len(data["scenes"])==1 and data["budget_id"]==EXTENDED_BUDGET_ID,
                "extended development fixture only")
    scene=data["scenes"][0]
    total=scene["duration_frames"]
    ref.require(450<=total<=EXTENDED_MAX_FRAMES,"extended scene frame budget")
    ref.index(data["scenes"],"scene_id")
    assets=ref.validate_assets(data)
    ref.validate_scene(scene)
    ref.validate_timeline(data,assets,total)
    import hashlib
    canonical=json.dumps(ref.canonical_value(ref.normalize_job(data)),sort_keys=True,
                         separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
    return ref.ResolvedJob(data["job_id"],(scene["scene_id"],),total,canonical,hashlib.sha256(canonical).hexdigest())

def safe_pointer(parts):
    # Use only schema field names and indices, never echo arbitrary user keys.
    allowed = {"schema_version","job_id","mode","project_id","seed","video","locale",
               "budget_id","renderer_commit","scenes","asset_manifest","rights_manifest_ref",
               "job_kind","audio_mode","narration","tts_manifests","timeline","scene_id",
               "duration_frames","visual_goal","claim_ids","style_id","objects","variables",
               "relations","events","camera","expected_motion","required_capabilities",
               "id","type","position","rotation_rad","scale","opacity","z_index","style",
               "radius","width","height","start","end","points","text","font_id","size_px",
               "align","x","y","min","max","step","children","initial","op","target_id",
               "start_frame","end_frame","params","easing","from","to","to_object_id",
               "child","center","angle_var","target","path_id","progress_var","object_id",
               "kind","relative_path","asset_id","sha256","byte_count","media_type",
               "review_status","allowed_use","zoom","fps_num","fps_den","sample_rate","channels"}
    return "".join("/"+str(p) for p in parts if isinstance(p, int) or p in allowed)


@dataclass(frozen=True)
class ValidatedJob:
    job: ref.ResolvedJob
    scene_capabilities: tuple[tuple[str, ...], ...]
    counts: tuple[tuple[str, int], ...]
    budget_id: str
    legacy_fixture_budget: bool


def count_points(obj):
    if obj["type"] in ("polyline", "curve"):
        return len(obj["points"])
    if obj["type"] == "line":
        return 2
    if obj["type"] == "axes":
        n = 0
        for axis in ("x", "y"):
            a = obj[axis]
            need(a["max"] > a["min"], "AXIS_RANGE")
            ratio = (a["max"]-a["min"])/a["step"]
            need(math.isfinite(ratio) and ratio <= 2048, "AXIS_TICK_BUDGET", code=5)
            n += math.floor(ratio)+1
        return n
    return 0


def scene_checks(scene, i, table, known):
    ptr = f"/scenes/{i}"
    objects = {o["id"]: o for o in scene["objects"]}
    variables = {v["id"]: v for v in scene["variables"]}
    derived = set()
    def add(kind, value, where):
        caps = table.get((kind, value))
        need(caps is not None, "UNSUPPORTED_OPERATION", where, 3)
        derived.update(caps)
    points = 0
    for k, o in enumerate(scene["objects"]):
        p = f"{ptr}/objects/{k}"
        add("object", o["type"], p+"/type")
        if o["type"] == "line":
            need(o["start"] != o["end"], "DEGENERATE_LINE", p)
        if o["type"] in ("polyline","curve"):
            need(any(a != b for a,b in zip(o["points"], o["points"][1:])), "DEGENERATE_PATH", p+"/points")
        try:
            points += count_points(o)
        except ValidationError as exc:
            raise ValidationError(exc.code, exc.reason, p) from exc
    for k, relation in enumerate(scene["relations"]):
        add("relation", relation["type"], f"{ptr}/relations/{k}")
    add("camera", scene["camera"]["type"], ptr+"/camera/type")
    if scene["camera"]["type"] == "fixed":
        # Same bounded transform as the native compiler. Fixed means time-invariant,
        # not necessarily the default origin or zoom. Production admission is unchanged.
        camera=scene["camera"]
        need(all(math.isfinite(v) and abs(v)<=8 for v in camera.get("position",[0,0]))
             and math.isfinite(camera.get("zoom",1)) and .5<=camera.get("zoom",1)<=3,
             "FIXED_CAMERA_TRANSFORM_OUT_OF_RANGE", ptr+"/camera", 3)
    for k,e in enumerate(scene["events"]):
        p = f"{ptr}/events/{k}"
        add("event", e["op"], p+"/op")
        add("easing", e["easing"], p+"/easing")
        target=e["target_id"]
        if e["op"]=="animate_variable":
            need(target in variables, "UNKNOWN_VARIABLE", p+"/target_id")
        elif e["op"].startswith("camera_"):
            need(target=="camera" and scene["camera"]["type"]=="animated", "INVALID_CAMERA_TARGET", p+"/target_id")
        else:
            need(target in objects, "UNKNOWN_OBJECT", p+"/target_id")
        if e["op"]=="morph":
            dest=e["params"]["to_object_id"]
            need(dest in objects and dest!=target, "INVALID_MORPH_TARGET", p+"/params/to_object_id")
    for k,m in enumerate(scene["expected_motion"]):
        p=f"{ptr}/expected_motion/{k}"
        add("expected_motion",m["kind"],p+"/kind")
        need(m["object_id"] in objects,"UNKNOWN_MOTION_OBJECT",p+"/object_id")
    declared=set(scene["required_capabilities"])
    need(declared <= known, "UNKNOWN_CAPABILITY", ptr+"/required_capabilities",3)
    need(derived <= declared, "CAPABILITY_UNDERDECLARED", ptr+"/required_capabilities",3)
    try:
        ref.validate_scene(scene)
    except ref.ProtocolError as exc:
        # Reference messages here are fixed strings, not user values; pointer is scene-level.
        raise ValidationError(2, "SCENE_SEMANTICS", ptr) from exc
    return tuple(sorted(declared)), points


def validate(raw: bytes) -> ValidatedJob:
    policy=resource("budgets.example.json")
    budget=policy["budget"]
    need(policy["status"]=="APPROVED_DEVELOPMENT_BUDGET" and policy["approval"] is not None,
         "BUDGET_NOT_APPROVED","/budget_id",5)
    need(len(raw)<=budget["max_document_bytes"],"DOCUMENT_BUDGET","",5)
    try:
        data=ref.load_json(raw,max_bytes=budget["max_document_bytes"],max_depth=budget["max_depth"])
    except ref.ProtocolError as exc:
        raise ValidationError(2,"INVALID_JSON","") from exc
    schema=ref.load_json(ref.SCHEMA.read_bytes())
    schema["$ref"]="#/$defs/job"
    err=next(Draft202012Validator(schema).iter_errors(data),None)
    if err is not None:
        raise ValidationError(2,"SCHEMA_VIOLATION",safe_pointer(err.absolute_path))
    # Frozen design fixtures use the old "pilot" ID. Only those exact canonical
    # vectors may use it; this does not create a production budget alias.
    legacy=data["budget_id"]=="pilot"
    extended=data["budget_id"]==EXTENDED_BUDGET_ID
    if extended:budget=budget_for(EXTENDED_BUDGET_ID)
    need(data["budget_id"]==budget["budget_id"] or
         (legacy and data["mode"]=="fixture" and data["project_id"]=="synthetic"),
         "UNKNOWN_BUDGET","/budget_id",5)
    need(data["mode"]=="fixture" and data["job_kind"]=="pilot",
         "PRODUCTION_BUDGET_UNAVAILABLE","/mode",5)
    counts={"frames":sum(s["duration_frames"] for s in data["scenes"]),
            "objects":sum(len(s["objects"]) for s in data["scenes"]),
            "events":sum(len(s["events"]) for s in data["scenes"]),
            "assets":len(data["asset_manifest"]),
            "asset_bytes":sum(a["byte_count"] for a in data["asset_manifest"])}
    for name, value in counts.items():
        need(value<=budget["max_"+name], "BUDGET_"+name.upper(),
             "/asset_manifest" if name.startswith("asset") else "/scenes",5)
    # Bound relation/variable/motion lists too, using existing event cap.
    for key in ("variables","relations","expected_motion"):
        need(sum(len(s[key]) for s in data["scenes"])<=budget["max_events"],
             "BUDGET_"+key.upper(),"/scenes",5)
    seen=set()
    for i,a in enumerate(data["asset_manifest"]):
        p=f"/asset_manifest/{i}"
        try:
            ref.safe_relative(a["relative_path"])
        except ref.ProtocolError as exc:
            raise ValidationError(2,"UNSAFE_ASSET_PATH",p+"/relative_path") from exc
        key=a["relative_path"].casefold()
        need(key not in seen,"ASSET_PATH_COLLISION",p+"/relative_path")
        seen.add(key)
        need(a["review_status"]!="rejected" and a["allowed_use"]!="unknown",
             "ASSET_NOT_ALLOWED",p)
    catalog=resource("capability-map-v1.json")
    table={(e["kind"],e["id"]):set(e["capabilities"]) for e in catalog["entries"]}
    known=set().union(*table.values())
    caps=[]
    points=0
    for i,scene in enumerate(data["scenes"]):
        c,n=scene_checks(scene,i,table,known)
        caps.append(c)
        points+=n
        need(points<=budget["max_points"],"BUDGET_POINTS",f"/scenes/{i}/objects",5)
    counts["points"]=points
    try:
        job=extended_job(data) if extended else ref.ResolvedJob.parse(raw)
    except ref.ProtocolError as exc:
        raise ValidationError(2,"JOB_SEMANTICS","") from exc
    if legacy:
        need(job.sha256 in {"5cae4ab938191ed2ecf1e62af788d1bb2b80f290c6eb4fdac92c153a54de0bc8",
                            "e5193f4bb1db30dd7fba08fa0e1f65b4b6c1759037a08e3137196b66884576ba"},
             "LEGACY_BUDGET_FIXTURE_ONLY","/budget_id",5)
    return ValidatedJob(job,tuple(caps),tuple(sorted(counts.items())),budget["budget_id"],legacy)
