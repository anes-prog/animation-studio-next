"""Generate and verify a native physics fixture using the shared scene contract."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import runpy
import subprocess

from animation_studio.simulation.pendulum import Pendulum,solve,rotation_events
from animation_studio.contracts.semantic import validate
from animation_studio.engines.manim_ce.compiler import check_scene
from animation_studio.runtime.store import RunStore
from animation_studio.media.verify import sha256_file
from animation_studio.quality.inspect import Expectation,decode_samples,measure,contact_sheet

ROOT=Path(__file__).resolve().parents[3]
VISUAL_LENGTH=2.8
PIVOT=(-.35,1.9)
GOLD="#F4C44E"


def prepare(out,revision):
    # Reuse only the verified development font manifest and general job envelope.
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)/"base"
        runpy.run_path(str(ROOT/"examples/pilots/sine_cycle.py"))["prepare"](ROOT/"examples/contracts/orbit-v1.json",base,revision)
        job=json.loads((base/"job.json").read_bytes())
        license_text=(base/"font-copyright.txt").read_bytes()
    p=Pendulum()
    result=solve(p)
    events,error=rotation_events(result)
    # Native screen scale: 120 px per logical unit.
    if error*VISUAL_LENGTH*120>2:
        raise ValueError("RENDER_INTERPOLATION_BUDGET")
    def obj(i,t,pos,**kw):return dict(id=i,type=t,position=pos,**kw)
    def fill(c):return {"fill":c,"stroke":c,"stroke_width":0}
    def text(i,s,y,size,c="#F1F5F9"):
        return obj(i,"text",[-.35,y],text=s,font_id="dejavu_sans",size_px=size,align="center",style=fill(c))
    objects=[text("title","WHY A PENDULUM SWINGS",5.9,49),text("sub","Gravity restores the angle.",4.95,39,"#B6C6D9"),
             obj("rail","line",[0,0],start=[-2.1,2.1],end=[1.4,2.1],style={"stroke":"#8395A9","stroke_width":5}),
             obj("rod","line",[0,0],start=[0,0],end=[0,-VISUAL_LENGTH],style={"stroke":"#42D9F5","stroke_width":6}),
             obj("bob","circle",[0,-VISUAL_LENGTH],radius=.27,style=fill(GOLD),z_index=3),
             obj("pendulum_group","group",list(PIVOT),rotation_rad=p.angle_rad,children=["rod","bob"]),
             obj("pivot","circle",list(PIVOT),radius=.10,style=fill("#F1F5F9"),z_index=4),
             text("takeaway","Energy changes form.",-3.25,43),
             text("note","IDEAL MODEL / NO FRICTION",-4.35,34,"#B6C6D9")]
    s=dict(schema_version="1.0",scene_id="physics_pendulum",duration_frames=p.frames,
           visual_goal="Show the ideal nonlinear pendulum swing under gravity, with no friction.",
           claim_ids=[],style_id="demo",objects=objects,variables=[],relations=[],events=events,
           camera={"type":"fixed"},expected_motion=[dict(object_id="pendulum_group",kind="rotate",start_frame=0,end_frame=p.frames)],
           required_capabilities=["geometry","continuous_motion","group","text"])
    job.update(job_id="physics_pendulum",scenes=[s],rights_manifest_ref="physics_fixture_rights")
    raw=json.dumps(job,sort_keys=True,indent=2).encode()+b"\n"
    checked=validate(raw);check_scene(checked.job.as_dict()["scenes"][0])
    out.mkdir()
    (out/"job.json").write_bytes(raw)
    result["renderer_binding"]={"event_count":len(events),"max_interpolation_angle_error_rad":error,
                               "max_native_interpolation_bound_px":error*VISUAL_LENGTH*120}
    (out/"simulation.json").write_text(json.dumps(result,indent=2)+"\n")
    (out/"font-copyright.txt").write_bytes(license_text)
    (out/"rights.json").write_text(json.dumps({"scope":"development only","geometry":"original procedural ideal pendulum",
        "font":job["asset_manifest"][0],"source":"Newtonian tangential equation theta''=-g/L sin(theta)",
        "audio":"none; silent fixture","production_approved":False},indent=2)+"\n")
    print(json.dumps({"numeric":result["oracle"],"binding":result["renderer_binding"]}),flush=True)


def verify(inputs,work,out):
    result=json.loads((inputs/"simulation.json").read_bytes())
    n=result["parameters"]["frames"];indices=list(range(0,n,30))+[n-1]
    with RunStore(work,"physics_pendulum") as store:
        assert store.verify()["succeeded"]==1
        path=store.output_path("render_scene","video")
        worker=json.loads(store.output_path("render_scene","report").read_bytes())
        assert sha256_file(path)==worker["sha256"]
        frames=decode_samples(path,width=1080,height=1920,count=n,indices=indices)
        oracle=Expectation("bob",(244,196,78),(20,45,225,388),0,n,"translate",80,400,20)
        errors=[]
        for i,f in frames.items():
            m=measure(f,oracle)
            assert oracle.min_pixels<=m["pixels"]<=oracle.max_pixels,(i,m)
            x,y=m["centroid"]
            a=result["rows"][i][1]
            ex=134.5+30*(PIVOT[0]+VISUAL_LENGTH*math.sin(a))
            ey=239.5-30*(PIVOT[1]-VISUAL_LENGTH*math.cos(a))
            errors.append(math.dist((x,y),(ex,ey)))
        assert max(errors)<=1.5,(max(errors),"DECODED_PHYSICS_ORACLE")
        out.mkdir()
        (out/"pendulum.mp4").write_bytes(path.read_bytes())
        (out/"contact.ppm").write_bytes(contact_sheet(frames,indices))
        for name in ("job.json","simulation.json","font-copyright.txt","rights.json"):
            (out/name).write_bytes((inputs/name).read_bytes())
    report={"scope":"silent synthetic development fixture","worker":worker,
            "max_decoded_centroid_error_analysis_px":max(errors),"sampled_frames":indices,
            "numerical_oracle":result["oracle"],"binding":result["renderer_binding"],
            "human_playback":"NOT_RUN","production_approved":False}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,sort_keys=True),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();s=p.add_subparsers(dest="command",required=True)
    a=s.add_parser("prepare");a.add_argument("out",type=Path);a.add_argument("revision")
    b=s.add_parser("verify");b.add_argument("inputs",type=Path);b.add_argument("work",type=Path);b.add_argument("out",type=Path)
    a=p.parse_args()
    if a.command=="prepare":prepare(a.out,a.revision)
    else:verify(a.inputs,a.work,a.out)
