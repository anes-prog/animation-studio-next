"""Strict R02.02 media + mathematical motion oracles; no Manim imports."""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from probe_environment import command, pixel_hash, sha, write

W,H,N=135,240,120
SAMPLES=(0,15,30,45,60,75,90,105,119)

def mask(frame, kind, xlo=0, xhi=W, ylo=80, yhi=160):
    pts=[]
    for y in range(ylo,yhi):
        for x in range(xlo,xhi):
            i=(y*W+x)*3
            r,g,b=frame[i:i+3]
            good=(r<95 and g>140 and b>140) if kind=="cyan" else (r>165 and g>105 and b<130)
            if good:
                pts.append((x,y))
    return pts

def center(pts):
    if not pts:
        raise ValueError("Expected colored target absent")
    return [sum(p[i] for p in pts)/len(pts) for i in (0,1)]

def morph_oracle(frames):
    stats=[]
    for n, frame in enumerate(frames):
        pts=mask(frame,"cyan")
        c=center(pts)
        if len(pts)<900 or abs(c[0]-67)>2 or abs(c[1]-119.5)>2:
            raise ValueError(f"Morph target missing or displaced at frame {n}")
        corner=len([p for p in pts if abs(p[0]-67)>17 and abs(p[1]-119.5)>17])
        stats.append({"frame":n,"area_px":len(pts),"centroid":c,"corner_px":corner})
    ratio=stats[-1]["area_px"]/stats[0]["area_px"]
    if not 0.68<ratio<0.90 or stats[0]["corner_px"]<40 or stats[-1]["corner_px"]>10:
        raise ValueError("Expected square-to-circle area/corner change absent")
    if len({s["area_px"] for s in stats})<15:
        raise ValueError("Insufficient intermediate geometric variation")
    return {"area_ratio":ratio,"sampled":[stats[i] for i in SAMPLES],
            "distinct_area_values":len({s["area_px"] for s in stats})}

def wave_oracle(frames):
    stats=[]
    for n,frame in enumerate(frames):
        theta=2*math.pi*n/N
        m=center(mask(frame,"gold",xlo=59,xhi=76))
        # Pixel centers at x=67, y=119.5; 15 pixels per logical unit.
        expected_marker=119.5+21*math.sin(theta)
        curve=center(mask(frame,"cyan",xlo=91,xhi=93))
        x=(curve[0]+0.5-W/2)/15
        expected_curve=119.5-21*math.sin(math.pi*x/3.3-theta)
        if abs(m[0]-67)>2 or abs(m[1]-expected_marker)>3.5 or abs(curve[1]-expected_curve)>3.5:
            raise ValueError(f"Wave mismatch frame {n}: marker {m}, curve {curve}, expected y {expected_marker},{expected_curve}")
        stats.append({"frame":n,"marker":m,"curve":curve,"expected_marker_y":expected_marker,
                      "expected_curve_y":expected_curve})
    if max(s["marker"][1] for s in stats)-min(s["marker"][1] for s in stats)<35:
        raise ValueError("Marker did not move through wave amplitude")
    return {"sampled":[stats[i] for i in SAMPLES],
            "max_marker_error_px":max(abs(s["marker"][1]-s["expected_marker_y"]) for s in stats),
            "max_curve_error_px":max(abs(s["curve"][1]-s["expected_curve_y"]) for s in stats)}

def stream(path, normalized=False):
    v=json.loads(command("ffprobe","-v","error","-count_frames","-show_streams","-of","json",str(path)))["streams"]
    if len(v)!=1:
        raise ValueError("Expected one silent video stream")
    s=v[0]
    required={"codec_type":"video","codec_name":"h264","pix_fmt":"yuv420p",
              "width":540,"height":960,"r_frame_rate":"30/1","avg_frame_rate":"30/1",
              "nb_read_frames":str(N)}
    for k,val in required.items():
        if s.get(k)!=val:
            raise ValueError(f"{k}: {s.get(k)!r} != {val!r}")
    if abs(float(s["duration"])-4)>0.001:
        raise ValueError("Duration mismatch")
    if normalized:
        if s.get("sample_aspect_ratio")!="1:1" or s.get("display_aspect_ratio")!="9:16":
            raise ValueError("Wrong explicit SAR/DAR")
    elif s.get("sample_aspect_ratio") not in (None,"N/A","0:1","1:1"):
        raise ValueError("Non-square source SAR")
    fs=json.loads(command("ffprobe","-v","error","-select_streams","v:0","-show_frames",
                          "-show_entries","frame=best_effort_timestamp","-of","json",str(path)))["frames"]
    pts=[int(f["best_effort_timestamp"]) for f in fs]
    if len(pts)!=N or pts[0]!=0 or any((b-a)*Fraction(s["time_base"])!=Fraction(1,30) for a,b in zip(pts,pts[1:])):
        raise ValueError("Invalid CFR PTS")
    return s

def run(raw, output, kind):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    video=output/(kind+".mp4")
    if video.exists() or video.resolve()==Path(raw).resolve():
        raise ValueError("Output already exists")
    source=stream(raw)
    before=pixel_hash(raw)
    temp=output/(kind+".pending.mp4")
    try:
        command("ffmpeg","-v","error","-xerror","-n","-i",str(raw),"-map","0:v:0",
                "-c:v","copy","-bsf:v","h264_metadata=sample_aspect_ratio=1/1",
                "-aspect","9:16","-movflags","+faststart",str(temp))
        stream(temp,True)
        if pixel_hash(temp)!=before:
            raise ValueError("Decoded pixel mismatch")
        command("ffmpeg","-v","error","-xerror","-i",str(temp),"-f","null","-")
        pixels=command("ffmpeg","-v","error","-i",str(temp),"-vf","scale=135:240",
                       "-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","-")
        size=W*H*3
        if len(pixels)!=N*size:
            raise ValueError("Decoded sample count mismatch")
        frames=[pixels[i*size:(i+1)*size] for i in range(N)]
        motion=(morph_oracle if kind=="morph" else wave_oracle)(frames)
        temp.replace(video)
        expr="+".join("eq(n\\,"+str(i)+")" for i in SAMPLES)
        command("ffmpeg","-v","error","-n","-i",str(video),"-vf",
                f"select={expr},scale=180:320,tile=3x3","-frames:v","1",
                str(output/(kind+"-contact.png")))
        write(output/(kind+"-report.json"),{"kind":kind,"scope":"development",
            "width":540,"height":960,"frames":N,"fps":30,"duration":4,
            "raw_sha256":sha(raw),"video_sha256":sha(video),"decoded_pixel_sha256":before,
            "raw_sar":source.get("sample_aspect_ratio"),"sar":"1:1","dar":"9:16",
            "cfr_pts":"PASS","pixel_identity":"PASS","full_decode":"PASS",
            "motion":"PASS","all_frames_checked":N,"oracle":motion})
    finally:
        if temp.exists(): temp.unlink()

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--raw",required=True);p.add_argument("--out",required=True)
    p.add_argument("--kind",choices=["morph","wave"],required=True)
    a=p.parse_args()
    run(a.raw,a.out,a.kind)
