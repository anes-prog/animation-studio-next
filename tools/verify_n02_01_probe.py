"""Build and independently verify a synthetic orbit preview (CI only)."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

def prepare(template,out,revision):
    job=json.loads(template.read_bytes())
    job["job_id"]="n02_orbit"
    job["budget_id"]="pilot_math_2d_v1"
    job["renderer_commit"]=revision
    scene=job["scenes"][0]
    scene["objects"][0]["style"]={"fill":"#F4B942","stroke":"#F4B942","stroke_width":0}
    scene["objects"][1]["style"]={"fill":"#36D5EE","stroke":"#36D5EE","stroke_width":0}
    out.write_text(json.dumps(job,sort_keys=True),encoding="utf-8")

def verify(root,out):
    import numpy as np
    from animation_studio.runtime.store import RunStore
    with RunStore(root,"n02_orbit") as s:
        integrity=s.verify()
        assert integrity["succeeded"]==1
        video=s.output_path("render_scene","video")
        report=json.loads(s.output_path("render_scene","report").read_bytes())
        assert report["frame_count"]==450 and report["decode"]=="PASS" and report["pts"]=="PASS"
        assert hashlib.sha256(video.read_bytes()).hexdigest()==report["sha256"]
        frames=[0,112,225,337,449]
        expr="+".join(f"eq(n,{i})" for i in frames)
        ffmpeg=shutil.which("ffmpeg")
        argv=[ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-threads","2","-i",str(video),
              "-vf",f"select='{expr}'","-fps_mode","passthrough","-frames:v","5","-f","rawvideo",
              "-pix_fmt","rgb24","-threads","2","pipe:1"]
        raw=subprocess.check_output(argv,timeout=45)
        pixels=np.frombuffer(raw,dtype=np.uint8).reshape(5,960,540,3)
        measured=[]
        for i,frame in zip(frames,pixels):
            mask=(frame[:,:,0]<105)&(frame[:,:,1]>145)&(frame[:,:,2]>175)
            y,x=np.nonzero(mask)
            assert len(x)>50,"moving marker not visible"
            angle=2*math.pi*i/450
            expected=(269.5+150*math.cos(angle),479.5-150*math.sin(angle))
            observed=(float(x.mean()),float(y.mean()))
            error=math.dist(expected,observed)
            assert error<=2, f"marker error {error}"
            measured.append({"frame":i,"expected_px":expected,"observed_px":observed,
                             "error_px":error,"pixels":len(x)})
        out.mkdir()
        shutil.copyfile(video,out/"segment.mp4")
        shutil.copyfile(s.manifest,out/"manifest.json")
        (out/"worker-report.json").write_text(json.dumps(report,indent=2)+"\n")
        result={"scope":"synthetic_preview_orbit_numeric_oracle","motion":"PASS",
                "samples":measured,"max_error_px":max(m["error_px"] for m in measured),
                "video_sha256":report["sha256"],"checkpoint_integrity":"PASS",
                "human_playback":"NOT_RUN","production_approved":False}
        (out/"motion-report.json").write_text(json.dumps(result,indent=2)+"\n")
        print("N02_MOTION="+json.dumps(result,sort_keys=True))
        print("N02_WORKER="+json.dumps(report,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("prepare")
    a.add_argument("template",type=Path);a.add_argument("out",type=Path);a.add_argument("revision")
    b=sub.add_parser("verify")
    b.add_argument("root",type=Path);b.add_argument("out",type=Path)
    args=p.parse_args()
    if args.cmd=="prepare": prepare(args.template,args.out,args.revision)
    else: verify(args.root,args.out)
