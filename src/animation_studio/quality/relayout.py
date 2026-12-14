"""Conservative text-only layout candidate search on native sampled bounds.

Only explicitly designated independent text is movable. Never infer scientific
label semantics from its identifier. No rendering, publishing or auto-approval.
"""
from copy import deepcopy
import math
from .layout import intersect, MIN_TEXT_HEIGHT, MAX_LAYOUT_SAMPLES
from .framing import SAFE
from ..runtime.manifest import digest, encode

def propose_text_layout(scene,layout,independent_ids):
    result={"status":"NO_PROPOSAL","auto_apply":False,"editorial_approved":False,
            "production_approved":False,"source_scene_sha256":digest(encode(scene)),
            "changes":[]}
    def stop(reason):
        return {**result,"reason":reason}
    if scene["camera"]["type"]!="fixed" or any(e["op"].startswith("camera_") for e in scene["events"]):
        return stop("CAMERA_NOT_FIXED")
    if not isinstance(independent_ids,(list,tuple)) or len(independent_ids)>16 or any(not isinstance(x,str) for x in independent_ids):
        raise ValueError("INDEPENDENT_TEXT_IDS")
    if len(set(independent_ids))!=len(independent_ids):raise ValueError("DUPLICATE_TEXT_ID")
    samples=layout.get("samples",[])
    if not 1<=len(samples)<=MAX_LAYOUT_SAMPLES:return stop("MISSING_LAYOUT_SAMPLES")
    if any(len(s["objects"])>64 for s in samples):raise ValueError("LAYOUT_OBJECT_BUDGET")
    objects={o["id"]:o for o in scene["objects"]}
    if any(i not in objects or objects[i]["type"]!="text" for i in independent_ids):
        raise ValueError("NOT_TEXT_OBJECT")
    linked={c for o in objects.values() if o["type"]=="group" for c in o["children"]}
    linked.update(e["target_id"] for e in scene["events"])
    linked.update(e["params"]["to_object_id"] for e in scene["events"] if e["op"]=="morph")
    linked.update(m["object_id"] for m in scene["expected_motion"])
    linked.update(r[k] for r in scene["relations"] for k in ("child","center","target","path_id") if k in r)
    flagged={i for sample in samples for w in sample["warnings"] for i in w["objects"]}
    candidate=deepcopy(scene)
    copies={o["id"]:o for o in candidate["objects"]}
    records=[{o["object_id"]:list(o["bounds"]) for o in sample["objects"]} for sample in samples]
    zoom=scene["camera"].get("zoom",1)
    if not .5<=zoom<=3:return stop("CAMERA_ZOOM")
    a,b,c,d=SAFE
    def safe(box):
        return a<=box[0]<box[2]<=c and b<=box[1]<box[3]<=d
    def valid_box(box):
        return len(box)==4 and all(math.isfinite(v) for v in box) and box[0]<=box[2] and box[1]<=box[3]
    if any(not valid_box(box) for rec in records for box in rec.values()):
        raise ValueError("LAYOUT_INVALID_BOUNDS")
    for oid in sorted(set(independent_ids)&flagged-linked):
        o=objects[oid]
        if o.get("rotation_rad",0)!=0 or o.get("opacity",1)<=0 or any(oid not in rec for rec in records):
            continue
        box=records[0][oid]
        if any(any(abs(x-y)>.01 for x,y in zip(box,rec[oid])) for rec in records):
            continue
        h=box[3]-box[1]
        if h<=0:continue
        size=o["size_px"]
        target=min(96,max(size,math.ceil(size*MIN_TEXT_HEIGHT/(4*h))))
        factor=target/size
        if factor>1.5:continue
        # Native text alignment anchor; scale measured bounds about that anchor.
        x=135+(o["position"][0]-scene["camera"].get("position",[0,0])[0])*30*zoom
        y=240-(o["position"][1]-scene["camera"].get("position",[0,0])[1])*30*zoom
        scaled=[x+(box[0]-x)*factor,y+(box[1]-y)*factor,x+(box[2]-x)*factor,y+(box[3]-y)*factor]
        # Deterministic bounded local search, maximum 60 analysis pixels.
        offsets=sorted(((dx,dy) for dx in range(-60,61,10) for dy in range(-60,61,10)),key=lambda v:(v[0]**2+v[1]**2,v[1],v[0]))
        for dx,dy in offsets:
            new=[scaled[0]+dx,scaled[1]+dy,scaled[2]+dx,scaled[3]+dy]
            if not safe(new) or 4*(new[3]-new[1])<MIN_TEXT_HEIGHT-1e-6:continue
            if any(intersect(new,other)>0 for rec in records for otherid,other in rec.items() if otherid!=oid):continue
            pos=[o["position"][0]+dx/(30*zoom),o["position"][1]-dy/(30*zoom)]
            if any(abs(v)>16 for v in pos):continue
            if pos==o["position"] and target==size:break
            copies[oid].update(position=pos,size_px=target)
            for rec in records:rec[oid]=new
            result["changes"].append({"object_id":oid,"old_position":o["position"],"new_position":pos,
                "old_size_px":size,"new_size_px":target,"predicted_bounds":new})
            break
    if not result["changes"]:return stop("NO_SAFE_INDEPENDENT_TEXT_CHANGE")
    return {**result,"status":"CANDIDATE","candidate_scene":candidate,
            "candidate_scene_sha256":digest(encode(candidate)),
            "requires":["contract_validation","native_rerender","motion_and_caption_recheck","editorial_review"]}
