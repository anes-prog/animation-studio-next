"""Bounded, explicit editorial sidecar and candidate verification for narrated jobs."""
from copy import deepcopy
from .manifest import decode,encode,digest,identifier
from ..quality.relayout import propose_text_layout

def admission(jobs,selection):
    if selection is None:return {}
    if not isinstance(selection,dict) or len(selection)>5:raise ValueError("EDITORIAL_SELECTION")
    from ..engines.registry import scene_engine
    byid={j["scene_id"]:decode(j["raw"])["scenes"][0] for j in jobs if scene_engine(j.get("engine","manim_ce")).text_relayout}
    result={}
    for sid,ids in selection.items():
        if sid not in byid or not isinstance(ids,list) or not 1<=len(ids)<=16 or not all(identifier(i) for i in ids) or len(set(ids))!=len(ids):
            raise ValueError("EDITORIAL_SELECTION")
        objects={o["id"]:o for o in byid[sid]["objects"]}
        if any(i not in objects or objects[i]["type"]!="text" for i in ids):raise ValueError("EDITORIAL_TEXT_ONLY")
        result[sid]=tuple(sorted(ids))
    return result

def candidate_job(raw,layout,ids):
    job=decode(raw);scene=job["scenes"][0]
    proposal=propose_text_layout(scene,layout,ids)
    if proposal["status"]!="CANDIDATE":return proposal,None
    candidate=deepcopy(job);candidate["scenes"]=[proposal["candidate_scene"]]
    changed={x["object_id"] for x in proposal["changes"]}
    if not changed or not changed<=set(ids):raise ValueError("EDITORIAL_CHANGE_SCOPE")
    old=scene["objects"];new=candidate["scenes"][0]["objects"]
    if len(old)!=len(new):raise ValueError("EDITORIAL_CHANGE_SCOPE")
    for a,b in zip(old,new):
        if a["id"] in changed:
            if a["type"]!="text" or {k:v for k,v in a.items() if k not in ("position","size_px")}!={k:v for k,v in b.items() if k not in ("position","size_px")}:
                raise ValueError("EDITORIAL_CHANGE_SCOPE")
        elif a!=b:raise ValueError("EDITORIAL_CHANGE_SCOPE")
    if {k:v for k,v in scene.items() if k!="objects"}!={k:v for k,v in candidate["scenes"][0].items() if k!="objects"}:raise ValueError("EDITORIAL_CHANGE_SCOPE")
    candidate["job_id"]="repair_"+digest(raw)[:24]
    return proposal,encode(candidate)

def compare_layout(before,after,proposal,motion):
    def issues(report):
        return {(w["code"],tuple(sorted(w["objects"]))) for sample in report["samples"] for w in sample["warnings"]}
    if not before.get("samples") or not after.get("samples"):return False
    if [x["frame"] for x in before["samples"]]!=[x["frame"] for x in after["samples"]]:return False
    old,new=issues(before),issues(after)
    changed={x["object_id"] for x in proposal["changes"]}
    # Strict reduction, no new warnings anywhere, all changed text warnings resolved.
    return (motion.get("status")=="NO_SAMPLED_ISSUES" and new<old
        and not any(changed.intersection(ids) for _,ids in new)
        and before["authored_motion_fraction"]==after["authored_motion_fraction"])
