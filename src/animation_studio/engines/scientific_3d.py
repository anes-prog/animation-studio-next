"""Bounded typed scientific 3D development adapter, separate from frozen v1.

No arbitrary expressions, model code, URLs, file paths or runtime installation.
Only normalized central inverse-square and inverse-cube-magnitude fields.
"""
import math
from .duration import valid_scene_frames

def validate_spec(spec):
    if not isinstance(spec,dict) or set(spec)!={"schema_version","field","strength","radii","camera_arc_deg","frames"}:
        raise ValueError("FIELD_SPEC_FIELDS")
    if type(spec["schema_version"]) is not int or spec["schema_version"]!=1 or spec["field"] not in ("inverse_square","inverse_cube"):
        raise ValueError("FIELD_SPEC_KIND")
    def bounded(v,a,b):
        return type(v) in (float,int) and math.isfinite(v) and a<=v<=b
    if not bounded(spec["strength"],.5,2):raise ValueError("FIELD_STRENGTH")
    r=spec["radii"]
    if not isinstance(r,list) or len(r)!=2 or not all(bounded(x,1.25,2.5) for x in r) or r[1]-r[0]<.5:
        raise ValueError("FIELD_RADII")
    arc=spec["camera_arc_deg"]
    if not isinstance(arc,list) or len(arc)!=2 or not all(bounded(x,-65,65) for x in arc) or not 30<=arc[1]-arc[0]<=120:
        raise ValueError("FIELD_CAMERA")
    if not (valid_scene_frames(spec["frames"],engine="vtk_3d",probe=True) or valid_scene_frames(spec["frames"],engine="vtk_3d")):raise ValueError("FIELD_FRAMES")
    return spec

def field_rows(spec):
    validate_spec(spec)
    exponent=2 if spec["field"]=="inverse_square" else 3
    dirs=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)]
    dirs += [(a,b,c) for a in (-1,1) for b in (-1,1) for c in (-1,1)]
    rows=[]
    for r in spec["radii"]:
        for d in dirs:
            p=[r*x/math.hypot(*d) for x in d]
            g=[-spec["strength"]*x/r**(exponent+1) for x in p]
            rows.append({"radius":r,"position":p,"vector":g})
    return rows

def camera_position(spec,frame):
    validate_spec(spec)
    if type(frame) is not int or not 0<=frame<spec["frames"]:raise ValueError("FIELD_FRAME")
    a,b=spec["camera_arc_deg"]
    t=math.radians(a+(b-a)*frame/(spec["frames"]-1))
    return (8.8*math.cos(t),8.8*math.sin(t),4.6)
