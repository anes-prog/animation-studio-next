"""Opt-in framing proposals for fixed-camera synthetic development scenes.

Uniform camera transforms preserve world geometry and animation timing.
Sampled pixel bounds cannot certify unsampled frames or scientific/editorial quality.
This module proposes a candidate only; it does not apply a correction to a live job.
"""
from copy import deepcopy
import math
from .inspect import WIDTH, HEIGHT, MAX_SAMPLES

SAFE=(28,32,219,322)
MIN_FACTOR=.85
MAX_FACTOR=1.25
MAX_SHIFT=2.5

def propose_framing(scene,diagnostic):
    def blocked(reason):
        return {"status":"NO_PROPOSAL","reason":reason,"auto_apply":False,
                "production_approved":False,"editorial_approved":False}
    if scene["camera"]["type"]!="fixed" or any(e["op"].startswith("camera_") for e in scene["events"]):
        return blocked("ANIMATED_CAMERA_REQUIRES_DIRECTOR")
    obs=diagnostic.get("observations",[])
    if not isinstance(obs,list) or not 1<=len(obs)<=MAX_SAMPLES:
        return blocked("INSUFFICIENT_SAMPLES")
    boxes=[o.get("content_bounds") for o in obs]
    if any(not isinstance(b,list) or len(b)!=4 or any(type(v) is not int for v in b)
           or not (0<=b[0]<b[2]<=WIDTH and 0<=b[1]<b[3]<=HEIGHT) for b in boxes):
        return blocked("INCOMPLETE_CONTENT_BOUNDS")
    box=[min(b[0] for b in boxes),min(b[1] for b in boxes),
         max(b[2] for b in boxes),max(b[3] for b in boxes)]
    x0,y0,x1,y1=box
    if x0<=2 or y0<=2 or x1>=WIDTH-2 or y1>=HEIGHT-2:
        return blocked("POSSIBLE_EXISTING_CLIPPING")
    a,b,c,d=SAFE
    fit=min((c-a)/(x1-x0),(d-b)/(y1-y0))
    if fit<MIN_FACTOR:
        return blocked("REQUIRES_LAYOUT_REDESIGN")
    zoom=float(scene["camera"].get("zoom",1))
    if not math.isfinite(zoom) or not .5<=zoom<=3:
        return blocked("CAMERA_ZOOM")
    factor=min(fit,MAX_FACTOR,3/zoom)
    if factor<MIN_FACTOR or zoom*factor<.5:
        return blocked("CAMERA_ZOOM")
    # Already balanced, do not perturb intentional framing.
    if a<=x0<x1<=c and b<=y0<y1<=d and factor<1.08:
        return blocked("ALREADY_WITHIN_TARGET")
    cx,cy=(x0+x1)/2,(y0+y1)/2
    tx,ty=(a+c)/2,(b+d)/2
    # Screen center (135,240), 30 analysis pixels per world unit at zoom 1.
    dx=(cx-WIDTH/2-(tx-WIDTH/2)/factor)/(30*zoom)
    dy=-(cy-HEIGHT/2-(ty-HEIGHT/2)/factor)/(30*zoom)
    old=scene["camera"].get("position",[0,0])
    pos=[old[0]+dx,old[1]+dy]
    if math.hypot(dx,dy)>MAX_SHIFT or any(not math.isfinite(v) or abs(v)>8 for v in pos):
        return blocked("CAMERA_SHIFT_REQUIRES_DIRECTOR")
    projected=[tx+factor*(x0-cx),ty+factor*(y0-cy),tx+factor*(x1-cx),ty+factor*(y1-cy)]
    if not (a-1e-8<=projected[0]<projected[2]<=c+1e-8 and b-1e-8<=projected[1]<projected[3]<=d+1e-8):
        return blocked("PROJECTED_BOUNDS_UNSAFE")
    camera={**scene["camera"],"position":pos,"zoom":zoom*factor}
    candidate=deepcopy(scene);candidate["camera"]=camera
    return {"status":"CANDIDATE","source_bounds":box,"projected_bounds":projected,
            "camera":camera,"candidate_scene":candidate,"scale_factor":factor,
            "sampled_only":True,"auto_apply":False,"production_approved":False,
            "editorial_approved":False,"requires":["native_render","motion_recheck","caption_recheck","editorial_review"]}
