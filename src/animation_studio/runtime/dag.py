"""Selective repair planning with existing RunStore; never starts a renderer."""
from .manifest import NodeSpec, digest, encode, identifier, is_sha
from .locks import require


def scene_dag(scene_inputs, *, audio_hash, assembly_settings_hash, quality_settings_hash):
    # Input digests must already bind scene-local normalized graph, timing, engine,
    # profile lock and relevant assets. Assembly includes the ordered scene list.
    require(isinstance(scene_inputs,(tuple,list)) and 1<=len(scene_inputs)<=24,"SCENE_COUNT",2)
    require(all(isinstance(v,(tuple,list)) and len(v)==2 and identifier(v[0])
                and len(v[0])<=48 and is_sha(v[1]) for v in scene_inputs),"SCENE_INPUT",2)
    ids=[v[0] for v in scene_inputs]
    require(len(ids)==len(set(ids)),"DUPLICATE_SCENE",2)
    require(all(is_sha(v) for v in (audio_hash,assembly_settings_hash,quality_settings_hash)),"DAG_DIGEST",2)
    specs=[]
    for sid,identity in scene_inputs:
        render="render-"+sid
        specs.append(NodeSpec(render,identity))
        specs.append(NodeSpec("quality-"+sid,quality_settings_hash,(render,)))
    assembly_identity=digest(encode({"order":ids,"audio":audio_hash,"settings":assembly_settings_hash}))
    specs.append(NodeSpec("assemble",assembly_identity,tuple("render-"+s for s in ids)))
    specs.append(NodeSpec("review",quality_settings_hash,("assemble",*("quality-"+s for s in ids))))
    return tuple(specs)


def repair_plan(reports):
    """Identify affected scenes only; unknown or missing reviews cannot pass."""
    require(isinstance(reports,list) and bool(reports),"REPORTS_REQUIRED",2)
    ids=set();affected=set();unknown=set()
    for report in reports:
        require(isinstance(report,dict) and identifier(report.get("scene_id")),"INVALID_REPORT",2)
        sid=report["scene_id"]
        require(sid not in ids,"DUPLICATE_REPORT",2);ids.add(sid)
        issues=report.get("issues")
        if report.get("status")=="ISSUES" and isinstance(issues,list) and issues:
            affected.add(sid)
        elif report.get("status")!="NO_SAMPLED_ISSUES" or issues!=[]:
            unknown.add(sid)
    return {"affected_scenes":sorted(affected),"unknown_scenes":sorted(unknown),
            "review_required":True,"auto_rerender":False,"production_approved":False}

def editorial_repair_plan(reports):
    """Identify candidate scene-local changes without invalidating unrelated work."""
    require(isinstance(reports,list) and 1<=len(reports)<=24,"REPORTS_REQUIRED",2)
    ids=set();affected=[];review=[]
    for r in reports:
        sid=r.get("scene_id")
        require(identifier(sid) and sid not in ids,"INVALID_REPORT",2);ids.add(sid)
        if r.get("status")=="CANDIDATE":
            require(is_sha(r.get("source_scene_sha256")) and is_sha(r.get("candidate_scene_sha256"))
                    and r.get("candidate_scene",{}).get("scene_id")==sid
                    and digest(encode(r["candidate_scene"]))==r["candidate_scene_sha256"]
                    and r["source_scene_sha256"]!=r["candidate_scene_sha256"],"CANDIDATE_IDENTITY",2)
            affected.append(sid)
        else:review.append(sid)
    return {"affected_scenes":sorted(affected),"review_scenes":sorted(review),
            "unchanged_scenes":sorted(ids-set(affected)),"auto_rerender":False,"production_approved":False}
