"""Bounded composition diagnostics on decoded portrait frames.

Pixel occupancy is a diagnostic, not object recognition or editorial approval.
Never resize or move a scientific diagram automatically from this report.
"""
from ..media.probe import require
from .inspect import WIDTH,HEIGHT,MAX_SAMPLES

# Analysis resolution is one quarter of the 1080x1920 output.
SAFE_X0,SAFE_X1=22,225
CAPTION_Y0,CAPTION_Y1=332,383
BACKGROUND=(16,24,32)

def analyze_frame(frame):
    require(isinstance(frame,bytes) and len(frame)==WIDTH*HEIGHT*3,"COMPOSITION_FRAME")
    import numpy as np
    rgb=np.frombuffer(frame,dtype=np.uint8).reshape(HEIGHT,WIDTH,3).astype(np.int16)
    foreground=np.max(np.abs(rgb-np.array(BACKGROUND,dtype=np.int16)),axis=2)>32
    # Ignore isolated compression noise; report rows with substantial content.
    rows=foreground.sum(axis=1)
    ys=np.flatnonzero(rows>=5)
    xs=np.flatnonzero(foreground.sum(axis=0)>=5)
    total=int(foreground.sum())
    band=int(foreground[CAPTION_Y0:CAPTION_Y1].sum())
    outside=int(foreground[:,:SAFE_X0].sum()+foreground[:,SAFE_X1:].sum())
    warnings=[]
    if total<WIDTH*HEIGHT*.025:warnings.append("LOW_FOREGROUND_OCCUPANCY")
    if band>=30:warnings.append("CONTENT_IN_CAPTION_BAND")
    if outside>=30:warnings.append("CONTENT_OUTSIDE_HORIZONTAL_SAFE_AREA")
    if len(xs) and len(ys) and (int(ys[-1])-int(ys[0])+1)<HEIGHT*.30:
        warnings.append("LIMITED_VERTICAL_CONTENT_SPAN")
    return {"foreground_fraction":round(total/(WIDTH*HEIGHT),6),
            "caption_band_pixels":band,"outside_horizontal_safe_pixels":outside,
            "content_bounds":[int(xs[0]),int(ys[0]),int(xs[-1])+1,int(ys[-1])+1] if len(xs) and len(ys) else None,
            "warnings":warnings}

def analyze_samples(frames):
    require(isinstance(frames,dict) and 1<=len(frames)<=MAX_SAMPLES and
            all(type(i) is int and 0<=i<2400 for i in frames),"COMPOSITION_SAMPLE_BUDGET")
    observations=[{"frame":i,**analyze_frame(frames[i])} for i in sorted(frames)]
    return {"scope":"sampled_uncaptioned_composition_diagnostic_only",
            "observations":observations,
            "warnings":sorted({w for o in observations for w in o["warnings"]}),
            "editorial_approved":False,"production_approved":False}
