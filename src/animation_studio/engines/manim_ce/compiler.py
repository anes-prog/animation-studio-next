"""Pure frame compiler for the initial development subset. No engine imports."""
import math
from ...contracts.semantic import ValidationError
from ..selector import supported

OPS={"move":"position","rotate":"rotation_rad","scale":"scale","fade":"opacity"}

def require(ok,reason):
    if not ok:
        raise ValidationError(3,reason,"/scenes")

def check_scene(scene):
    require(supported(scene),"UNSUPPORTED_WORKER_SUBSET")
    require(bool(scene["objects"]) and bool(scene["expected_motion"]),"EMPTY_OR_UNASSERTED_SCENE")
    # Creation/path reveal and combined lifecycle semantics are N02.02.
    require(all(e["op"] in set(OPS)|{"animate_variable"} for e in scene["events"]),
            "WORKER_OPERATION_NOT_IMPLEMENTED")
    for obj in scene["objects"]:
        style=obj.get("style",{})
        require(all(len(style[k])==7 for k in ("fill","stroke") if k in style),
                "ALPHA_COLOR_NOT_IMPLEMENTED")
        require(style.get("stroke_width",2)<=12,"STROKE_OUT_OF_RANGE")
    # Bound geometry before native allocation. No scientific claims inferred.
    for frame in range(scene["duration_frames"]):
        for s in sample(scene,frame).values():
            require(all(math.isfinite(v) and abs(v)<=16 for v in s["position"]) and
                    0<s["scale"]<=8 and abs(s["rotation_rad"])<=1000,
                    "TRANSFORM_OUT_OF_RANGE")
    for o in scene["objects"]:
        dimensions=[o[k] for k in ("radius","width","height") if k in o]
        coordinates=[o[k] for k in ("start","end") if k in o]+o.get("points",[])
        require(all(v<=8 for v in dimensions) and all(abs(v)<=16 for pair in coordinates for v in pair),
                "GEOMETRY_OUT_OF_RANGE")

def easing(kind,a):
    if kind=="linear": return a
    if kind=="smooth": return a*a*(3-2*a)
    if kind=="ease_in": return a*a
    if kind=="ease_out": return 1-(1-a)**2
    raise ValidationError(3,"UNKNOWN_EASING","/scenes")

def lerp(a,b,t):
    if isinstance(a,list):
        return [x+(y-x)*t for x,y in zip(a,b)]
    return a+(b-a)*t

def sample(scene,frame):
    """Absolute frame state, with half-open event spans and terminal carry."""
    states={o["id"]:{"position":list(o["position"]),"scale":o.get("scale",1),
             "rotation_rad":o.get("rotation_rad",0),"opacity":o.get("opacity",1)}
            for o in scene["objects"]}
    variables={v["id"]:v["initial"] for v in scene["variables"]}
    for event in sorted(scene["events"],key=lambda e:(e["start_frame"],e["id"])):
        if frame<event["start_frame"]:
            continue
        a=min(1,(frame-event["start_frame"])/(event["end_frame"]-event["start_frame"]))
        v=lerp(event["params"]["from"],event["params"]["to"],easing(event["easing"],a))
        if event["op"]=="animate_variable":
            variables[event["target_id"]]=v
        else:
            states[event["target_id"]][OPS[event["op"]]]=v
    remaining=list(scene["relations"])
    while remaining:
        children={r["child"] for r in remaining}
        ready=[r for r in remaining if r["center"] not in children]
        require(bool(ready),"RELATION_CYCLE")
        for r in ready:
            x,y=states[r["center"]]["position"]
            angle=variables[r["angle_var"]]
            states[r["child"]]["position"]=[x+r["radius"]*math.cos(angle),y+r["radius"]*math.sin(angle)]
            remaining.remove(r)
    return states
