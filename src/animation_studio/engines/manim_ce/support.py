"""Conservative v1 execution combinations; pure Python, no native imports."""
from ...contracts.semantic import ValidationError

LEAF={"circle","rect","line","polyline","curve","text","axes"}
PATH={"line","polyline","curve"}

def require(ok,reason):
    if not ok:
        raise ValidationError(3,reason,"/scenes")

def check_support(scene):
    objects={o["id"]:o for o in scene["objects"]}
    events=scene["events"]
    groups={o["id"] for o in objects.values() if o["type"]=="group"}
    children={c for o in objects.values() if o["type"]=="group" for c in o["children"]}
    relation_ids=set()
    for r in scene["relations"]:
        ids=(r["child"],r["center"]) if r["type"]=="orbit" else (r["target"],r["path_id"])
        require(not (set(ids)&(groups|children)),"GROUP_RELATION_UNSUPPORTED")
        relation_ids.update(ids)
    require(not any(e["target_id"] in relation_ids for e in events),"ANIMATED_RELATION_ENDPOINT")
    require(scene["camera"]["type"]=="fixed" or any(e["op"].startswith("camera_") for e in events),
            "UNANIMATED_MOVING_CAMERA")
    morph_targets=set()
    morph_sources=set()
    for e in events:
        op=e["op"]; target=e["target_id"]
        if op=="create":
            kind=objects[target]["type"]
            require(kind in {"circle","text"} or (kind in PATH and "fill" not in objects[target].get("style",{})),
                    "CREATE_REQUIRES_OPEN_PATH_OR_CIRCLE_OR_TEXT")
            require(sum(x["op"]=="create" and x["target_id"]==target for x in events)==1,
                    "REPEATED_CREATE")
        if op=="style":
            kind=objects[target]["type"]
            require(kind not in {"group","axes"},"STYLE_TARGET_UNSUPPORTED")
            if kind=="text":
                require(set(e["params"]["from"])=={"fill"} and set(e["params"]["to"])=={"fill"},"TEXT_STYLE_FILL_ONLY")
            require(set(e["params"]["from"])==set(e["params"]["to"]),"STYLE_KEYS_MISMATCH")
        if op=="morph":
            dest=e["params"]["to_object_id"]
            source=objects[target];template=objects[dest]
            require(source["type"] in {"circle","rect"} and template["type"] in {"circle","rect"},
                    "MORPH_TOPOLOGY_UNSUPPORTED")
            require(not ({target,dest}&(children|relation_ids|morph_targets|morph_sources)),
                    "MORPH_COMPOSITION_UNSUPPORTED")
            require(template.get("opacity",1)==0 and source.get("opacity",1)>0,
                    "MORPH_TEMPLATE_MUST_BE_HIDDEN")
            require(not any(x is not e and x["target_id"] in {target,dest} for x in events),
                    "MORPH_LIFECYCLE_UNSUPPORTED")
            for k,default in (("position",[0,0]),("rotation_rad",0),("scale",1),("style",{})):
                require(source.get(k,default)==template.get(k,default),"MORPH_POSE_STYLE_MISMATCH")
            morph_targets.add(dest);morph_sources.add(target)
    for o in objects.values():
        if o["type"]=="group":
            require(not o.get("style"),"GROUP_STYLE_UNSUPPORTED")
        if o["type"]=="text":
            require(o["font_id"]=="dejavu_sans" and o["text"].isascii()
                    and all(32<=ord(c)<127 for c in o["text"]) and bool(o["text"].strip())
                    and len(o["text"])<=80 and 12<=o["size_px"]<=96,"TEXT_FONT_OR_GLYPH_UNSUPPORTED")
        require(-100<=o.get("z_index",0)<=100,"Z_INDEX_OUT_OF_RANGE")
    require(not any(m["object_id"] in morph_targets for m in scene["expected_motion"]),
            "MORPH_TEMPLATE_MOTION_UNSUPPORTED")
    # Axes, group and rectangle creation remain blocked. Group transforms are composed
    # in local coordinates; the frozen contract rejects overlapping ancestry writes.
    return True

def supported(scene):
    try:
        return check_support(scene)
    except ValidationError:
        return False
