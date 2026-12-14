"""Native object bounds and teaching-motion diagnostics, not automatic relayout.

The renderer supplies actual transformed Mobject bounds. Intended contacts,
scientific labels and intentional overlaps remain editorial decisions.
"""
from itertools import combinations
import math
from .composition import SAFE_X0,SAFE_X1,CAPTION_Y0,CAPTION_Y1
from .inspect import WIDTH,HEIGHT
MAX_LAYOUT_SAMPLES=12
MIN_TEXT_HEIGHT=32 # final 1080x1920 pixels; heuristic, not approval

def indices(count):
    if type(count) is not int or not 1<=count<=2400:
        raise ValueError("LAYOUT_FRAME_BUDGET")
    return sorted({round(i*(count-1)/11) for i in range(12)})

def screen_bounds(bounds,pose):
    x0,y0,x1,y1=bounds
    x,y=pose["position"];s=30*pose["zoom"]
    return [135+(x0-x)*s,240-(y1-y)*s,135+(x1-x)*s,240-(y0-y)*s]

def intersect(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))

def inspect_layout(items,pose):
    if len(items)>64:raise ValueError("LAYOUT_OBJECT_BUDGET")
    observed=[];warnings=[]
    for oid,kind,world in items:
        b=screen_bounds(world,pose)
        if not all(math.isfinite(v) for v in b):raise ValueError("LAYOUT_NONFINITE")
        height=(b[3]-b[1])*4
        observed.append({"object_id":oid,"kind":kind,"bounds":b,"height_final_px":height})
        def warn(code):warnings.append({"code":code,"objects":[oid]})
        if kind=="text":
            if height<MIN_TEXT_HEIGHT:warn("SMALL_TEXT")
            if b[0]<SAFE_X0 or b[2]>SAFE_X1 or b[1]<0 or b[3]>HEIGHT:warn("TEXT_OUTSIDE_SAFE_AREA")
            if intersect(b,[0,CAPTION_Y0,WIDTH,CAPTION_Y1])>0:warn("TEXT_IN_CAPTION_BAND")
    # AABB overlaps are only candidates, not proof of visible collision.
    for a,b in combinations(observed,2):
        if a["kind"]!="text" and b["kind"]!="text":continue
        area=intersect(a["bounds"],b["bounds"])
        if area>4:
            warnings.append({"code":"POSSIBLE_TEXT_OVERLAP","objects":[a["object_id"],b["object_id"]]})
    return {"objects":observed,"warnings":warnings}

def summarize(scene,samples):
    if len(samples)>MAX_LAYOUT_SAMPLES:raise ValueError("LAYOUT_SAMPLE_BUDGET")
    n=scene["duration_frames"]
    # Union of authored instructional animation intervals, not camera or fades.
    spans=sorted((e["start_frame"],e["end_frame"]) for e in scene["events"]
                 if e["op"] in ("move","rotate","scale","morph","create","animate_variable"))
    total=0;end=0
    for a,b in spans:
        total+=max(0,b-max(a,end));end=max(end,b)
    codes=sorted({w["code"] for s in samples for w in s["warnings"]})
    if total/n<.35:codes.append("LOW_AUTHORED_MOTION_COVERAGE")
    return {"scope":"native_bounds_sampled_editorial_diagnostics","samples":samples,
            "authored_motion_fraction":round(total/n,6),"warnings":sorted(codes),
            "editorial_approved":False,"production_approved":False}
