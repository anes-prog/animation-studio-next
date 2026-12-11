"""Candidate v1 semantic contract checks. No renderer, provider or evaluation of code."""
from dataclasses import dataclass
import json
import math
import re
from pathlib import Path

MAX_BYTES=1_000_000
MAX_DEPTH=32
MAX_NODES=100_000
class ContractError(ValueError):
    pass

def load_strict(data: bytes):
    if len(data)>MAX_BYTES:
        raise ContractError("Document byte limit")
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                raise ContractError("Duplicate key: "+k)
            out[k]=v
        return out
    def constant(x):
        raise ContractError("Non-finite constant")
    try:
        value=json.loads(data.decode("utf-8"),object_pairs_hook=pairs,parse_constant=constant)
    except (UnicodeError,ValueError,RecursionError) as e:
        raise ContractError(str(e)) from e
    todo=[(value,0)]
    count=0
    while todo:
        node,depth=todo.pop()
        count+=1
        if count>MAX_NODES or depth>MAX_DEPTH:
            raise ContractError("Document complexity limit")
        if isinstance(node,float) and not math.isfinite(node):
            raise ContractError("Non-finite number")
        if isinstance(node,dict):
            todo.extend((v,depth+1) for v in node.values())
        elif isinstance(node,list):
            todo.extend((v,depth+1) for v in node)
    return value

def unique_index(items,key="id"):
    out={}
    for item in items:
        k=item[key]
        if k in out:
            raise ContractError("Duplicate identifier: "+k)
        out[k]=item
    return out

def span(item,limit):
    a,b=item["start_frame"],item["end_frame"]
    if not 0<=a<b<=limit:
        raise ContractError("Invalid half-open frame interval")
    return a,b

def acyclic(edges):
    marks={}
    def visit(node):
        if marks.get(node)==1:
            raise ContractError("Cyclic object or relation graph")
        if marks.get(node)==2:
            return
        marks[node]=1
        for child in edges.get(node,()):
            visit(child)
        marks[node]=2
    for node in edges:
        visit(node)

@dataclass(frozen=True)
class SceneContract:
    scene_id: str
    duration_frames: int
    object_ids: tuple[str,...]
    capabilities: tuple[str,...]

def validate_scene(s):
    # Caller MUST perform JSON Schema validation first.
    objects=unique_index(s["objects"])
    variables=unique_index(s["variables"])
    if objects.keys() & variables.keys() or "camera" in objects or "camera" in variables:
        raise ContractError("Ambiguous or reserved identifier")
    unique_index(s["events"])
    edges={k:set() for k in objects}
    parents={}
    for key,o in objects.items():
        if o["type"]=="group":
            for child in o["children"]:
                if child not in objects or child in parents:
                    raise ContractError("Unknown child or multiple parents")
                parents[child]=key
                edges[key].add(child)
        if o["type"]=="axes":
            for r in (o["x_range"],o["y_range"]):
                if not r[0]<r[1] or r[2]<=0:
                    raise ContractError("Invalid axes range")
    acyclic(edges)
    def family(k):
        out={k}
        for child in edges[k]:
            out.update(family(child))
        return out
    for v in variables.values():
        if not v["min"]<=v["initial"]<=v["max"]:
            raise ContractError("Invalid variable bounds")
    drivers=set()
    dependencies={k:set() for k in objects}
    for r in s["relations"]:
        if r["type"]=="orbit":
            child,parent,var=r["child"],r["center"],r["angle_var"]
        else:
            child,parent,var=r["target"],r["path_id"],r["progress_var"]
            if parent in objects and objects[parent]["type"] not in ("polyline","curve"):
                raise ContractError("Path must be polyline or curve")
        if child not in objects or parent not in objects or var not in variables:
            raise ContractError("Unknown relation reference")
        if child in drivers:
            raise ContractError("Multiple position relations")
        if r["type"]=="follow_path" and not 0<=variables[var]["min"]<=variables[var]["max"]<=1:
            raise ContractError("Path progress out of range")
        drivers.add(child)
        dependencies[child].add(parent)
    acyclic(dependencies)
    writes=[]
    for e in s["events"]:
        a,b=span(e,s["duration_frames"])
        op,target=e["op"],e["target_id"]
        if op=="animate_variable":
            if target not in variables:
                raise ContractError("Unknown variable target")
            v=variables[target]
            if not all(v["min"]<=e["params"][k]<=v["max"] for k in ("from","to")):
                raise ContractError("Variable event outside declared range")
            targets={"variable:"+target}
        elif op.startswith("camera_"):
            if target!="camera" or s["camera"]["type"]!="moving":
                raise ContractError("Invalid camera target")
            targets={"camera"}
        else:
            if target not in objects:
                raise ContractError("Unknown object target")
            affected=family(target)
            if affected & drivers and op in ("move","rotate","scale","morph"):
                raise ContractError("Event conflicts with position relation")
            # Conservative Manim family write conflict: even different properties
            # can overwrite one another when independent animations interpolate.
            targets={"object:"+k for k in affected}
        for prev_a,prev_b,prev_targets in writes:
            if a<prev_b and prev_a<b and targets & prev_targets:
                raise ContractError("Overlapping animation write sets")
        writes.append((a,b,targets))
    for m in s["expected_motion"]:
        span(m,s["duration_frames"])
        if m["object_id"] not in objects or objects[m["object_id"]].get("opacity",1)==0:
            raise ContractError("Unknown or invisible motion target")
    return SceneContract(s["scene_id"],s["duration_frames"],tuple(objects),tuple(s["required_capabilities"]))

def validate_job(j):
    v=j["video"]
    if v["width"]*16!=v["height"]*9:
        raise ContractError("Incorrect vertical aspect")
    if j["silent_fixture"] and j["mode"]!="fixture":
        raise ContractError("Private job cannot be silent fixture")
    unique_index(j["scenes"],"scene_id")
    assets=unique_index(j["asset_manifest"],"asset_id")
    models=tuple(validate_scene(s) for s in j["scenes"])
    for s in j["scenes"]:
        for o in s["objects"]:
            for key in ("asset_id","font_id"):
                if key in o and o[key] not in assets:
                    raise ContractError("Unknown asset reference")
    total=sum(s.duration_frames for s in models)
    if total>2400:
        raise ContractError("Total frame bound exceeded")
    return models
