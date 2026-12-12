"""Bounded colour-marker oracles on sampled decoded frames.

Trusted fixture-specific expectations only. A colour mask is not general
object tracking or proof of occlusion, scientific correctness, or aesthetics.
"""
from dataclasses import dataclass
from itertools import combinations
import math

from ..media.probe import MediaError, local_file, require, run, video_grid

WIDTH, HEIGHT = 270, 480
MAX_SAMPLES = 24
MAX_EXPECTATIONS = 8


@dataclass(frozen=True)
class Expectation:
    object_id: str
    color: tuple[int, int, int]
    safe_box: tuple[int, int, int, int]  # half-open in analysis pixels
    start_frame: int
    end_frame: int  # exclusive
    kind: str  # translate or hold
    min_pixels: int
    max_pixels: int
    min_excursion: float = 3.0
    tolerance: int = 24


def validate_expectation(e, count):
    from ..runtime.manifest import identifier
    require(isinstance(e, Expectation) and identifier(e.object_id), "ORACLE_ID")
    require(isinstance(e.color, tuple) and len(e.color) == 3
            and all(type(v) is int and 0 <= v <= 255 for v in e.color), "ORACLE_COLOR")
    require(isinstance(e.safe_box, tuple) and len(e.safe_box) == 4
            and all(type(v) is int for v in e.safe_box), "ORACLE_BOX")
    x0,y0,x1,y1=e.safe_box
    require(0 <= x0 < x1 <= WIDTH and 0 <= y0 < y1 <= HEIGHT, "ORACLE_BOX")
    require(type(e.start_frame) is int and type(e.end_frame) is int
            and 0 <= e.start_frame < e.end_frame <= count, "ORACLE_SPAN")
    require(e.kind in ("translate", "hold") and (e.kind != "translate" or e.end_frame-e.start_frame >= 2),
            "ORACLE_KIND")
    require(type(e.min_pixels) is int and type(e.max_pixels) is int
            and 0 < e.min_pixels <= e.max_pixels <= WIDTH*HEIGHT, "ORACLE_AREA")
    require(type(e.min_excursion) in (float,int) and math.isfinite(e.min_excursion)
            and 0 < e.min_excursion <= WIDTH+HEIGHT and type(e.tolerance) is int
            and 0 <= e.tolerance <= 48, "ORACLE_THRESHOLD")


def sample_indices(expectations, count):
    require(type(count) is int and 1 <= count <= 2400, "FRAME_BUDGET")
    require(isinstance(expectations,(list,tuple)) and 1 <= len(expectations) <= MAX_EXPECTATIONS,
            "ORACLE_BUDGET")
    indices = set()
    ids=set()
    for e in expectations:
        validate_expectation(e,count)
        require(e.object_id not in ids,"DUPLICATE_ORACLE")
        ids.add(e.object_id)
        a,b=e.start_frame,e.end_frame-1
        indices.update((a,(a+b)//2,b))
    require(len(indices)<=MAX_SAMPLES,"SAMPLE_BUDGET")
    return sorted(indices)


def decode_samples(path, *, width, height, count, indices, ffmpeg="ffmpeg", ffprobe="ffprobe"):
    video_grid(path,width=width,height=height,count=count,ffprobe=ffprobe)
    require(isinstance(indices,list) and 1 <= len(indices) <= MAX_SAMPLES
            and all(type(i) is int and 0<=i<count for i in indices)
            and indices==sorted(set(indices)), "SAMPLE_INDICES")
    # select uses trusted integer indices only; downsample for bounded memory.
    expr="+".join(f"eq(n\\,{i})" for i in indices)
    p=run([ffmpeg,"-v","error","-xerror","-nostdin","-threads","2",
           "-protocol_whitelist","file,pipe","-i",local_file(path),"-map","0:v:0",
           "-vf",f"select={expr},scale={WIDTH}:{HEIGHT}:flags=area",
           "-fps_mode","passthrough","-pix_fmt","rgb24","-threads","2","-f","rawvideo","pipe:1"])
    size=WIDTH*HEIGHT*3
    require(len(p.stdout)==size*len(indices),"SAMPLE_DECODE_COUNT")
    return {i:p.stdout[j*size:(j+1)*size] for j,i in enumerate(indices)}


def measure(frame,e):
    require(isinstance(frame,bytes) and len(frame)==WIDTH*HEIGHT*3,"INVALID_FRAME")
    r,g,b=e.color;t=e.tolerance
    x0,y0=WIDTH,HEIGHT;x1=y1=-1;nx=ny=n=0
    for i,(a,c,d) in enumerate(zip(frame[0::3],frame[1::3],frame[2::3])):
        if abs(a-r)<=t and abs(c-g)<=t and abs(d-b)<=t:
            y,x=divmod(i,WIDTH)
            n+=1;nx+=x;ny+=y
            x0=min(x0,x);x1=max(x1,x);y0=min(y0,y);y1=max(y1,y)
    return {"pixels":n,"bounds":[x0,y0,x1+1,y1+1] if n else None,
            "centroid":[nx/n,ny/n] if n else None}


def inspect_samples(scene_id,frames,expectations,count):
    from ..runtime.manifest import identifier
    require(identifier(scene_id),"SCENE_ID")
    required=sample_indices(expectations,count)
    require(isinstance(frames,dict) and set(frames)==set(required),"SAMPLE_COVERAGE")
    issues=[];observations=[]
    for e in expectations:
        selected=[i for i in required if e.start_frame<=i<e.end_frame]
        data=[{"frame":i,**measure(frames[i],e)} for i in selected]
        def issue(code):
            issues.append({"id":f"{scene_id}:{e.object_id}:{code}","scene_id":scene_id,
                           "object_id":e.object_id,"code":code})
        if any(d["pixels"]<e.min_pixels for d in data):issue("MARKER_MISSING_OR_OCCLUDED")
        if any(d["pixels"]>e.max_pixels for d in data):issue("MARKER_AREA_EXCESS")
        a,b,c,d=e.safe_box
        if any(m["bounds"] and not (a<=m["bounds"][0] and b<=m["bounds"][1]
                                    and m["bounds"][2]<=c and m["bounds"][3]<=d) for m in data):
            issue("MARKER_OUTSIDE_SAFE_BOX")
        centers=[m["centroid"] for m in data if m["centroid"] is not None]
        excursion=max((math.dist(a,b) for a,b in combinations(centers,2)),default=0.0)
        if e.kind=="translate" and excursion<e.min_excursion:issue("EXPECTED_MOTION_ABSENT")
        if e.kind=="hold" and excursion>=e.min_excursion:issue("UNEXPECTED_HOLD_MOTION")
        observations.append({"object_id":e.object_id,"kind":e.kind,"excursion_px":excursion,"samples":data})
    return {"scene_id":scene_id,"scope":"sampled_marker_diagnostic_only","sample_indices":required,
            "observations":observations,"issues":issues,"status":"ISSUES" if issues else "NO_SAMPLED_ISSUES",
            "human_playback":"NOT_RUN","editorial_approved":False,"production_approved":False}


def contact_sheet(frames, indices):
    """Portable RGB PPM contact sheet, rows ordered by explicit frame IDs in report."""
    require(isinstance(indices,list) and 1<=len(indices)<=MAX_SAMPLES and set(frames)==set(indices),"SHEET_COVERAGE")
    require(all(isinstance(frames[i],bytes) and len(frames[i])==WIDTH*HEIGHT*3 for i in indices),"INVALID_FRAME")
    cols=min(4,len(indices));rows=(len(indices)+cols-1)//cols
    blank=b"\x00"*(WIDTH*3)
    pixels=bytearray()
    for row in range(rows):
        for y in range(HEIGHT):
            for col in range(cols):
                j=row*cols+col
                pixels.extend(frames[indices[j]][y*WIDTH*3:(y+1)*WIDTH*3] if j<len(indices) else blank)
    return f"P6\n{cols*WIDTH} {rows*HEIGHT}\n255\n".encode()+pixels
