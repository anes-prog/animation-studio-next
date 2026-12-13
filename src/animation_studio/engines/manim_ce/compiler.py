"""Pure absolute frame compiler, no native engine imports."""
import math
from ...contracts.semantic import ValidationError
from .support import check_support, require

OPS={"move":"position","rotate":"rotation_rad","scale":"scale","fade":"opacity"}

def style_for(o):
    return {"fill":"#36D5EE","stroke":"#36D5EE","stroke_width":2,**o.get("style",{})}

def check_scene(scene):
    check_support(scene)
    require(bool(scene["objects"]) and bool(scene["expected_motion"]),"EMPTY_OR_UNASSERTED_SCENE")
    styles=[o.get("style",{}) for o in scene["objects"]]
    styles += [e["params"][k] for e in scene["events"] if e["op"]=="style" for k in ("from","to")]
    for style in styles:
        require(all(len(style[k]) in (7,9) for k in ("fill","stroke") if k in style),"COLOR_FORMAT")
        require(style.get("stroke_width",2)<=12,"STROKE_OUT_OF_RANGE")
    for o in scene["objects"]:
        dimensions=[o[k] for k in ("radius","width","height") if k in o]
        coordinates=[o[k] for k in ("start","end") if k in o]+o.get("points",[])
        require(all(v<=8 for v in dimensions) and all(abs(v)<=16 for pair in coordinates for v in pair),"GEOMETRY_OUT_OF_RANGE")
        if o["type"]=="axes":
            require(all(abs(o[k][v])<=1000 for k in ("x","y") for v in ("min","max")) and
                    all((o[k]["max"]-o[k]["min"])/o[k]["step"]<=20 for k in ("x","y")),"AXIS_NATIVE_TICK_LIMIT")
    for frame in range(scene["duration_frames"]+1):
        cam=camera_state(scene,frame)
        require(.5<=cam["zoom"]<=3 and all(abs(v)<=8 for v in cam["position"]),"CAMERA_TRANSFORM_OUT_OF_RANGE")
        for s in sample(scene,frame).values():
            require(all(math.isfinite(v) and abs(v)<=16 for v in s["position"]) and
                    0<s["scale"]<=8 and abs(s["rotation_rad"])<=1000 and
                    -100<=s["z_index"]<=100,"TRANSFORM_OUT_OF_RANGE")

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

def alpha(e,frame):
    return easing(e["easing"],max(0,min(1,(frame-e["start_frame"])/(e["end_frame"]-e["start_frame"]))))

def color(a,b,t):
    rgba=len(a)==9 or len(b)==9
    if rgba:
        a=a if len(a)==9 else a+"FF"
        b=b if len(b)==9 else b+"FF"
    return "#"+"".join(f"{round(lerp(int(a[i:i+2],16),int(b[i:i+2],16),t)):02X}" for i in ((1,3,5,7) if rgba else (1,3,5)))

def split_color(value):
    """Keep alpha separate from object/group opacity for native rendering."""
    return value[:7],int(value[7:9],16)/255 if len(value)==9 else 1.0

def transform(p,s):
    x,y=p; angle=s["rotation_rad"]; scale=s["scale"]
    c,d=math.cos(angle),math.sin(angle)
    return [s["position"][0]+scale*(x*c-y*d),s["position"][1]+scale*(x*d+y*c)]

def arc_point(points,t):
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:])]
    distance=sum(lengths)*t
    require(sum(lengths)>0,"DEGENERATE_PATH")
    for a,b,length in zip(points,points[1:],lengths):
        if length>0 and distance<=length:
            return lerp(a,b,max(0,min(1,distance/length)))
        distance-=length
    return list(points[-1])

def reveal_points(points,t):
    """Exact arc-length prefix of a piecewise-linear path, no native parameter ambiguity."""
    if t>=1:
        return points
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:])]
    require(sum(lengths)>0,"DEGENERATE_PATH")
    remaining=sum(lengths)*t
    result=[list(points[0])]
    for a,b,length in zip(points,points[1:],lengths):
        if length==0: continue
        if remaining<=length:
            result.append(lerp(a,b,max(0,min(1,remaining/length))))
            return result
        result.append(list(b))
        remaining-=length
    return result

def camera_state(scene,frame):
    c=scene["camera"]
    state={"position":list(c.get("position",[0,0])),"zoom":c.get("zoom",1)}
    for e in sorted(scene["events"],key=lambda e:(e["start_frame"],e["id"])):
        if e["op"] in ("camera_pan","camera_zoom") and frame>=e["start_frame"]:
            state["position" if e["op"]=="camera_pan" else "zoom"]=lerp(e["params"]["from"],e["params"]["to"],alpha(e,frame))
    return state

def sample(scene,frame):
    objects={o["id"]:o for o in scene["objects"]}
    states={o["id"]:{"position":list(o["position"]),"scale":o.get("scale",1),
             "rotation_rad":o.get("rotation_rad",0),"opacity":o.get("opacity",1),
             "z_index":o.get("z_index",0),"style":style_for(o),"reveal":1.0,
             "morph":None,"fill_enabled":o["type"] in ("circle","rect","text") or "fill" in o.get("style",{})}
            for o in objects.values()}
    variables={v["id"]:v["initial"] for v in scene["variables"]}
    for e in sorted(scene["events"],key=lambda e:(e["start_frame"],e["id"])):
        op=e["op"]; target=e["target_id"]; p=e["params"]; t=alpha(e,frame)
        if op=="create":
            states[target]["reveal"]=t
            continue
        if frame<e["start_frame"] or op.startswith("camera_"): continue
        if op=="style":
            for k in p["from"]:
                states[target]["style"][k]=lerp(p["from"][k],p["to"][k],t) if k=="stroke_width" else color(p["from"][k],p["to"][k],t)
                if k=="fill": states[target]["fill_enabled"]=True
        elif op=="morph":
            states[target]["morph"]=(p["to_object_id"],t)
        elif op=="animate_variable":
            variables[target]=lerp(p["from"],p["to"],t)
        else:
            states[target][OPS[op]]=lerp(p["from"],p["to"],t)
    remaining=list(scene["relations"])
    def target(r): return r["child"] if r["type"]=="orbit" else r["target"]
    def source(r): return r["center"] if r["type"]=="orbit" else r["path_id"]
    while remaining:
        targets={target(r) for r in remaining}
        ready=[r for r in remaining if source(r) not in targets]
        require(bool(ready),"RELATION_CYCLE")
        for r in ready:
            src=source(r)
            if r["type"]=="orbit":
                x,y=states[src]["position"]; angle=variables[r["angle_var"]]
                states[target(r)]["position"]=[x+r["radius"]*math.cos(angle),y+r["radius"]*math.sin(angle)]
            else:
                o=objects[src]
                points=[o["start"],o["end"]] if o["type"]=="line" else o["points"]
                states[target(r)]["position"]=arc_point([transform(p,states[src]) for p in points],variables[r["progress_var"]])
            remaining.remove(r)
    children={c for o in objects.values() if o["type"]=="group" for c in o["children"]}
    def compose(oid,parent=None):
        s=states[oid]
        if parent is not None:
            s["position"]=transform(s["position"],parent)
            s["scale"]*=parent["scale"]
            s["rotation_rad"]+=parent["rotation_rad"]
            s["opacity"]*=parent["opacity"]
            s["z_index"]+=parent["z_index"]
        if objects[oid]["type"]=="group":
            for c in objects[oid]["children"]: compose(c,s)
    for oid in objects:
        if oid not in children: compose(oid)
    return states
