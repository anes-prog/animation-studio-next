"""Original 16-second unit-circle/sine pilot and full decoded-frame checks."""
import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys

N=480
CX=-.25
CY=2.8
GY=-1.65
R=1.45
X0=-3.20
X1=2.65
# R04.01 approved inclusive pixel bounds on 540x960 grid; never widen in a fixture.
SAFE_AREA=(40,90,450,775)
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
LICENSE=Path("/usr/share/doc/fonts-dejavu-core/copyright")
GOLD="#F4C44E"
CYAN="#42D9F5"
WHITE="#F1F5F9"
MUTED="#8395A9"

def obj(i,t,p,**kw): return dict(id=i,type=t,position=p,**kw)
def stroke(c,w=3): return {"stroke":c,"stroke_width":w}
def fill(c): return {"fill":c,"stroke":c,"stroke_width":0}
def line(i,a,b,c=MUTED,w=3): return obj(i,"line",[0,0],start=a,end=b,style=stroke(c,w))
def label(i,text,y,size=46,x=CX,c=WHITE): return obj(i,"text",[x,y],text=text,font_id="dejavu_sans",size_px=size,align="center",style=fill(c),z_index=4)
def event(i,op,target,a,b,p): return dict(id=i,op=op,target_id=target,start_frame=a,end_frame=b,easing="linear",params=p)
def motion(i,k): return dict(object_id=i,kind=k,start_frame=0,end_frame=N)

def prepare(template,out,revision):
    t=json.loads(template.read_bytes())
    t.update(job_id="sine_pilot",budget_id="pilot_math_2d_v1",renderer_commit=revision,rights_manifest_ref="sine_pilot_rights")
    points=[[X0+(X1-X0)*i/60,GY+R*math.sin(2*math.pi*i/60)] for i in range(61)]
    ring=[[CX+R*math.cos(2*math.pi*i/120),CY+R*math.sin(2*math.pi*i/120)] for i in range(121)]
    lengths=[math.dist(a,b) for a,b in zip(points,points[1:])]
    cumulative=[0.]
    for l in lengths: cumulative.append(cumulative[-1]+l)
    progress=[v/cumulative[-1] for v in cumulative]
    progress[-1]=1.
    objects=[
        label("title","FROM CIRCLE TO WAVE",6.03,46),
        label("subtitle","One turn. One sine cycle.",5.28,36,c="#B6C6D9"),
        obj("ring","polyline",[0,0],points=ring,style=stroke("#536A80",4)),
        line("circle_x",[CX-1.8,CY],[CX+1.8,CY],"#536A80",2),
        line("circle_y",[CX,CY-1.8],[CX,CY+1.8],"#536A80",2),
        obj("origin","circle",[CX,CY],radius=.055,style=fill(WHITE)),
        obj("arm","line",[CX,CY],start=[0,0],end=[R,0],style=stroke(CYAN,6),z_index=1),
        obj("orbit_dot","circle",[CX+R,CY],radius=.14,style=fill(GOLD),z_index=5),
        label("circle_label","Height / radius = sin(theta)",.7,36),
        line("baseline",[X0-.12,GY],[X1+.12,GY],"#536A80",3),
        line("axis",[X0,GY-R-.15],[X0,GY+R+.15],"#536A80",3),
        obj("curve","curve",[0,0],points=points,style=stroke(CYAN,5),z_index=1),
        obj("wave_dot","circle",points[0],radius=.14,style=fill(GOLD),z_index=5),
        label("phase0","0",-3.43,31,x=X0,c="#B6C6D9"),
        label("phase1","pi",-3.43,31,x=(X0+X1)/2,c="#B6C6D9"),
        label("phase2","2pi",-3.43,31,x=X1,c="#B6C6D9"),
        label("takeaway","Same normalized height.",-4.04,40),
        label("footer","SINE  /  PERIOD = 2pi",-4.70,30,c="#B6C6D9"),
    ]
    events=[event("turn","animate_variable","theta",0,N,{"from":0,"to":2*math.pi}),
            event("arm_turn","rotate","arm",0,N,{"from":0,"to":2*math.pi})]
    for i in range(60):
        events.append(event(f"phase_{i:02d}","animate_variable","progress",i*8,(i+1)*8,{"from":progress[i],"to":progress[i+1]}))
    s=t["scenes"][0]
    s.update(scene_id="sine_cycle",duration_frames=N,visual_goal="A rotating unit-circle point and a phase-matched sine graph show the same normalized vertical height.",
             objects=objects,events=events,variables=[dict(id="theta",initial=0,min=0,max=2*math.pi),dict(id="progress",initial=0,min=0,max=1)],
             relations=[dict(type="orbit",child="orbit_dot",center="origin",angle_var="theta",radius=R),
                        dict(type="follow_path",target="wave_dot",path_id="curve",progress_var="progress")],
             expected_motion=[motion("orbit_dot","orbit"),motion("wave_dot","path"),motion("arm","rotate")],
             required_capabilities=["geometry","continuous_motion","graph","text"])
    b=FONT.read_bytes()
    t["asset_manifest"]=[dict(asset_id="dejavu_sans",relative_path="fonts/dejavu.ttf",media_type="font/ttf",kind="font",
        byte_count=len(b),sha256=hashlib.sha256(b).hexdigest(),provenance="Ubuntu fonts-dejavu-core, unmodified system font",
        creator="DejaVu contributors",license_id="Bitstream Vera and DejaVu font terms",license_revision="distribution package copyright",
        license_ref="https://dejavu-fonts.github.io/License.html",allowed_use="development",review_status="approved",approval_evidence_id="dev_font_review")]
    out.mkdir()
    (out/"job.json").write_text(json.dumps(t,sort_keys=True,indent=2)+"\n")
    shutil.copyfile(LICENSE,out/"font-copyright.txt")
    (out/"rights.json").write_text(json.dumps({"scope":"development_only","font":t["asset_manifest"][0],"font_license_sha256":hashlib.sha256(LICENSE.read_bytes()).hexdigest(),
        "geometry_and_text":"Original procedural geometry and original wording generated in this task; no third-party imagery, audio or footage.",
        "scientific_reference":["https://openstax.org/books/precalculus-2e/pages/5-2-unit-circle-sine-and-cosine-functions","https://openstax.org/books/algebra-and-trigonometry-2e/pages/8-1-graphs-of-the-sine-and-cosine-functions"],
        "license_source":"https://dejavu-fonts.github.io/License.html","release_approval":False},indent=2))

def within_safe_area(bounds):
    left,top,right,bottom=bounds
    x0,y0,x1,y1=SAFE_AREA
    return x0<=left<=right<=x1 and y0<=top<=bottom<=y1

def verify(preview_root,final_root,inputs,out):
    import numpy as np
    from animation_studio.runtime.store import RunStore
    out.mkdir()
    results={}
    # Decode every frame to a common 540x960 comparison grid, no frame skips.
    # Gold markers separated by disjoint vertical ROIs. Oracle is independent of compiler.
    def marker(f,lo,hi):
        r,g,b=f[lo:hi].transpose(2,0,1)
        y,x=np.nonzero((r>180)&(g>135)&(g<235)&(b<120))
        assert len(x)>35,"marker missing"
        return float(x.mean()),float(y.mean()+lo)
    def screen(x,y): return (269.5+60*x,479.5-60*y)
    def expected(i):
        theta=2*math.pi*i/N
        # Independent analytic interpolation bound: sine chord max error <= (2pi/60)^2/8.
        y=R*math.sin(theta)
        return screen(CX+R*math.cos(theta),CY+y),screen(X0+(X1-X0)*i/N,GY+y)
    def read_frame(stream,size):
        b=bytearray()
        while len(b)<size:
            c=stream.read(size-len(b))
            if not c: break
            b.extend(c)
        return b
    tracks={}
    for mode,root,w,h in (("preview",preview_root,540,960),("final",final_root,1080,1920)):
        with RunStore(root,"sine_pilot") as store:
            assert store.verify()["succeeded"]==1
            v=store.output_path("render_scene","video")
            r=json.loads(store.output_path("render_scene","report").read_bytes())
            assert (r["width"],r["height"],r["frame_count"],r["fps"],r["pts"],r["decode"])==(w,h,N,"30/1","PASS","PASS")
            assert hashlib.sha256(v.read_bytes()).hexdigest()==r["sha256"]
            cmd=["/usr/bin/ffmpeg","-hide_banner","-loglevel","error","-nostdin","-threads","2","-i",str(v),"-vf","scale=540:960:flags=area","-f","rawvideo","-pix_fmt","rgb24","-threads","2","pipe:1"]
            errors=[]; tracks[mode]=[]; safe=0; labels=[]; bounds=[]
            sheet=[]
            with subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                for i in range(N):
                    raw=read_frame(proc.stdout,540*960*3)
                    assert len(raw)==540*960*3,("short decode",mode,i)
                    f=np.frombuffer(raw,dtype=np.uint8).reshape(960,540,3)
                    a,b=marker(f,170,430),marker(f,475,700)
                    ea,eb=expected(i)
                    errors.append([math.dist(a,ea),math.dist(b,eb)])
                    tracks[mode].append([a,b])
                    # Include muted foreground, not only the bright text/markers.
                    foreground=np.max(np.abs(f.astype(np.int16)-np.array([16,24,32],dtype=np.int16)),axis=2)>24
                    yy,xx=np.nonzero(foreground)
                    box=(int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max()))
                    assert within_safe_area(box),("R04 safe bounds",mode,i,box)
                    bounds.append(box)
                    safe+=1
                    if i in (0,120,240,360,479):
                        from PIL import Image
                        sheet.append(Image.fromarray(f.copy()).resize((270,480)))
                        title=f[90:145,40:451]
                        labels.append(int(((title[:,:,0]>185)&(title[:,:,1]>185)&(title[:,:,2]>185)).sum()))
                assert not proc.stdout.read(1),"extra frame"
                assert proc.wait(timeout=10)==0
            assert max(max(x) for x in errors)<=2,(mode,max(max(x) for x in errors))
            assert min(labels)>150,labels
            from PIL import Image
            contact=Image.new("RGB",(270*len(sheet),480))
            for j,im in enumerate(sheet):contact.paste(im,(270*j,0))
            contact.save(out/(mode+"-contact.jpg"),quality=90)
            shutil.copyfile(v,out/(mode+".mp4"))
            shutil.copyfile(store.manifest,out/(mode+"-manifest.json"))
            (out/(mode+"-worker.json")).write_text(json.dumps(r,indent=2))
            results[mode]={"worker":r,"all_frames_checked":N,"max_orbit_error_px_on_common_grid":max(e[0] for e in errors),
                           "max_wave_error_px_on_common_grid":max(e[1] for e in errors),"safe_area_frames":safe,"foreground_bounds":[min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds)],"title_pixels_samples":labels}
    difference=max(math.dist(p,q) for a,b in zip(tracks["preview"],tracks["final"]) for p,q in zip(a,b))
    assert difference<=2,difference
    for name in ("job.json","font-copyright.txt","rights.json"): shutil.copyfile(inputs/name,out/name)
    result={"scope":"technical_pilot_review_not_human_playback","all_checks":"PASS","duration_seconds":N/30,"preview_final_max_marker_delta_px":difference,"results":results,
            "scientific_oracle":"phase-matched orbit and sine; 60 chord samples, every decoded frame checked against analytic sine",
            "safe_area_common_grid":list(SAFE_AREA),"foreground_mask":"max absolute RGB difference from background #101820 >24","human_playback":"REQUIRED_NOT_RUN","production_approved":False}
    (out/"report.json").write_text(json.dumps(result,indent=2))
    print("N02_PILOT="+json.dumps(result,sort_keys=True))

if __name__=="__main__":
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
    a=sp.add_parser("prepare");a.add_argument("template",type=Path);a.add_argument("out",type=Path);a.add_argument("revision")
    b=sp.add_parser("verify")
    for name in ("preview_root","final_root","inputs","out"): b.add_argument(name,type=Path)
    x=p.parse_args()
    if x.cmd=="prepare": prepare(x.template,x.out,x.revision)
    else: verify(x.preview_root,x.final_root,x.inputs,x.out)
