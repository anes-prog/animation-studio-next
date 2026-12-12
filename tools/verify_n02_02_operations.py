"""Original synthetic operation fixtures and independent decoded-pixel oracles."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess

COLORS={"cyan":"#36D5EE","gold":"#F4B942","green":"#27DF75","red":"#F04050","white":"#F0F0F0"}
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
N=450
def style(c,fill=True):
    return {"fill":COLORS[c],"stroke":COLORS[c],"stroke_width":0} if fill else {"stroke":COLORS[c],"stroke_width":3}
def obj(i,t,p,**kw): return dict(id=i,type=t,position=p,**kw)
def ev(i,op,target,a,b,params): return dict(id=i,op=op,target_id=target,start_frame=a,end_frame=b,params=params,easing="linear")
def motion(i,k,a=0,b=N): return dict(object_id=i,kind=k,start_frame=a,end_frame=b)
def base(template,revision,name,objects,events,assertions,caps,**kw):
    job=copy.deepcopy(template)
    job.update(job_id="ops_"+name,budget_id="pilot_math_2d_v1",renderer_commit=revision)
    s=job["scenes"][0]
    s.update(scene_id=name,visual_goal="Synthetic "+name+" operation verification",objects=objects,events=events,
             variables=[],relations=[],camera={"type":"fixed"},expected_motion=assertions,required_capabilities=caps)
    s.update(kw)
    return job
def prepare(template,out,revision):
    t=json.loads(template.read_bytes())
    out.mkdir()
    g=base(t,revision,"geometry",[
      obj("square","rect",[-1.8,1.8],width=2,height=2,style=style("gold")),
      obj("circle_template","circle",[-1.8,1.8],radius=1,opacity=0,style=style("gold")),
      obj("pair","group",[-1.8,-2],children=["marker","bar"]),
      obj("marker","circle",[0,0],radius=.23,style=style("cyan"),z_index=2),
      obj("bar","rect",[.7,0],width=.5,height=.2,style=style("green")),
      obj("color","circle",[1.8,1.8],radius=.65,style=style("red"))],
      [ev("shape","morph","square",0,300,{"to_object_id":"circle_template"}),
       ev("move_group","move","pair",0,450,{"from":[-1.8,-2],"to":[1.8,-2]}),
       ev("turn_group","rotate","pair",0,450,{"from":0,"to":math.pi/2}),
       ev("grow_group","scale","pair",0,450,{"from":1,"to":1.5}),
       ev("paint","style","color",0,300,{"from":{"fill":COLORS["red"]},"to":{"fill":"#FFFFFF"}})],
      [motion("square","morph",0,300),motion("marker","move"),motion("pair","rotate"),motion("color","style",0,300)],
      ["geometry","continuous_motion","morph","group","style"])
    points=[[-3+i*.1,math.sin(-3+i*.1)] for i in range(61)]
    graph=base(t,revision,"graph",[
      obj("axes","axes",[0,0],x={"min":-3,"max":3,"step":1},y={"min":-2,"max":2,"step":1},style={"stroke":"#555E68","stroke_width":1}),
      obj("wave","curve",[0,0],points=points,style=style("gold",False)),
      obj("marker","circle",points[0],radius=.16,style=style("cyan"),z_index=3),
      obj("draw","line",[0,3],start=[-2,0],end=[2,0],style={**style("red",False),"stroke_width":6}),
      obj("label","text",[0,5],text="Sampled sine curve",font_id="dejavu_sans",size_px=60,align="center",style=style("white"))],
      [ev("progress","animate_variable","progress",0,450,{"from":0,"to":1}),ev("reveal","create","draw",0,300,{})],
      [motion("marker","path"),motion("draw","graph",0,300)],
      ["geometry","continuous_motion","graph","text"],
      variables=[dict(id="progress",initial=0,min=0,max=1)],relations=[dict(type="follow_path",target="marker",path_id="wave",progress_var="progress")])
    raw=FONT.read_bytes()
    graph["asset_manifest"]=[dict(asset_id="dejavu_sans",relative_path="fonts/dejavu.ttf",media_type="font/ttf",kind="font",
       byte_count=len(raw),sha256=hashlib.sha256(raw).hexdigest(),provenance="Ubuntu fonts-dejavu-core system package, development only",
       creator="DejaVu fonts contributors",license_id="Bitstream Vera and DejaVu font terms",
       license_revision="distribution package copyright",license_ref="/usr/share/doc/fonts-dejavu-core/copyright",
       allowed_use="development",review_status="approved",approval_evidence_id="dev_font_review")]
    camera=base(t,revision,"camera",[
      obj("marker","circle",[1,0],radius=.25,style=style("cyan")),
      obj("fixed","rect",[-1,-2],width=1,height=.5,style=style("gold"))],
      [ev("pan","camera_pan","camera",0,450,{"from":[0,0],"to":[1.5,1]}),
       ev("zoom","camera_zoom","camera",0,450,{"from":1,"to":1.5})],
      [motion("marker","camera")],["geometry","continuous_motion","camera"],camera={"type":"animated"})
    orbit=copy.deepcopy(t)
    orbit.update(job_id="ops_orbit",budget_id="pilot_math_2d_v1",renderer_commit=revision)
    orbit["scenes"][0]["objects"][0]["style"]=style("gold")
    orbit["scenes"][0]["objects"][1]["style"]=style("cyan")
    for name,j in (("geometry",g),("graph",graph),("camera",camera),("orbit",orbit)):
        (out/(name+".json")).write_text(json.dumps(j,sort_keys=True))

def verify(root,jobs,out):
    import numpy as np
    from animation_studio.runtime.store import RunStore
    out.mkdir()
    samples=[0,75,150,225,300,449]
    def mask(frame,c):
        r,g,b=frame.astype(np.int16).transpose(2,0,1)
        if c=="cyan": return (r<105)&(g>145)&(b>175)
        if c=="gold": return (r>180)&(g>110)&(g<225)&(b<125)
        if c=="red": return (r>160)&(g<110)&(b<130)
        if c=="green": return (r<110)&(g>150)&(b<170)
        return (r>185)&(g>185)&(b>185)
    def centroid(m):
        y,x=np.nonzero(m)
        assert len(x)>25
        return float(x.mean()),float(y.mean())
    def screen(p): return (269.5+60*p[0],479.5-60*p[1])
    def error(m,p): return math.dist(centroid(m),screen(p))
    def independent_path(t):
        pts=[(-3+i*.1,math.sin(-3+i*.1)) for i in range(61)]
        lengths=[math.dist(a,b) for a,b in zip(pts,pts[1:])]
        remaining=sum(lengths)*t
        for a,b,l in zip(pts,pts[1:],lengths):
            if remaining<=l: return tuple(a[k]+(b[k]-a[k])*remaining/l for k in (0,1))
            remaining-=l
        return pts[-1]
    reports={}
    for name in ("geometry","graph","camera","orbit"):
        with RunStore(root,"ops_"+name) as store:
            assert store.verify()["succeeded"]==1
            video=store.output_path("render_scene","video")
            report=json.loads(store.output_path("render_scene","report").read_bytes())
            assert report["frame_count"]==450 and report["decode"]=="PASS" and report["pts"]=="PASS"
            assert hashlib.sha256(video.read_bytes()).hexdigest()==report["sha256"]
            expr="+".join(f"eq(n,{i})" for i in samples)
            raw=subprocess.check_output(["/usr/bin/ffmpeg","-hide_banner","-loglevel","error","-nostdin","-threads","2",
                "-i",str(video),"-vf",f"select='{expr}'","-fps_mode","passthrough","-frames:v",str(len(samples)),
                "-f","rawvideo","-pix_fmt","rgb24","-threads","2","pipe:1"],timeout=45)
            frames=np.frombuffer(raw,dtype=np.uint8).reshape(len(samples),960,540,3)
            errs=[]
            for i,f in zip(samples,frames):
                t=i/N
                if name=="geometry": p=(-1.8+3.6*t,-2)
                elif name=="graph": p=independent_path(t)
                elif name=="camera": p=((1-1.5*t)*(1+.5*t),-t*(1+.5*t))
                else: p=(2.5*math.cos(2*math.pi*t),2.5*math.sin(2*math.pi*t))
                errs.append(error(mask(f,"cyan"),p))
            assert max(errs)<=2, (name,errs)
            extra={}
            if name=="geometry":
                areas=[int(mask(f,"gold").sum()) for f in frames]
                assert .73<areas[4]/areas[0]<.85 and len(set(areas[:5]))>=4,areas
                assert areas[4]==areas[5] or abs(areas[4]-areas[5])<100
                green_errors=[]
                for i,f in zip(samples,frames):
                    t=i/N
                    p=(-1.8+3.6*t+.7*(1+.5*t)*math.cos(math.pi*t/2),-2+.7*(1+.5*t)*math.sin(math.pi*t/2))
                    green_errors.append(error(mask(f,"green"),p))
                assert max(green_errors)<=2,green_errors
                # Interior of separate style object, not edge antialiasing.
                rgb=[tuple(int(v) for v in f[371,378]) for f in frames]
                assert rgb[0][0]>180 and rgb[0][1]<110 and min(rgb[4])>220,rgb
                extra={"morph_area_px":areas,"group_child_error_px":green_errors,"style_rgb":rgb}
            if name=="graph":
                widths=[]
                for f in frames:
                    _,x=np.nonzero(mask(f,"red")[275:325,:])
                    widths.append(int(x.max()-x.min()+1) if len(x) else 0)
                assert widths[0]==0 and 50<widths[1]<70 and 230<=widths[4]<=250,widths
                labels=[int(mask(f,"white")[:250,:].sum()) for f in frames]
                assert min(labels)>100,labels
                extra={"revealed_line_width_px":widths,"label_visible_pixels":labels}
            if name=="camera":
                areas=[int(mask(f,"cyan").sum()) for f in frames]
                assert 2.0<areas[-1]/areas[0]<2.5,areas
                extra={"zoom_marker_area_px":areas}
            dst=out/name
            dst.mkdir()
            shutil.copyfile(video,dst/"segment.mp4")
            shutil.copyfile(jobs/(name+".json"),dst/"job.json")
            shutil.copyfile(store.manifest,dst/"manifest.json")
            (dst/"worker.json").write_text(json.dumps(report,indent=2))
            reports[name]={"worker":report,"samples":samples,"marker_errors_px":errs,"max_error_px":max(errs),**extra}
    result={"scope":"four_distinct_synthetic_development_previews","all_checks":"PASS","reports":reports,"human_playback":"NOT_RUN","production_approved":False}
    (out/"report.json").write_text(json.dumps(result,indent=2))
    print("N02_OPS="+json.dumps(result,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser(); s=p.add_subparsers(dest="cmd",required=True)
    a=s.add_parser("prepare");a.add_argument("template",type=Path);a.add_argument("out",type=Path);a.add_argument("revision")
    b=s.add_parser("verify");b.add_argument("root",type=Path);b.add_argument("jobs",type=Path);b.add_argument("out",type=Path)
    args=p.parse_args()
    if args.cmd=="prepare":prepare(args.template,args.out,args.revision)
    else:verify(args.root,args.jobs,args.out)
