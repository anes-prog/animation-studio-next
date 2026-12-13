"""Create original synthetic 64-second motion fixture; no AI, speech or provider."""
import argparse
from array import array
import copy
import hashlib
import json
import math
from pathlib import Path
import sys
import wave

ROOT=Path(__file__).resolve().parents[3]
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
N=480
GOLD="#F4C44E"
CYAN="#42D9F5"
WHITE="#F1F5F9"
MUTED="#8395A9"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,d):
    path.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n",encoding="utf-8")


def obj(i,t,p,**kw):
    return dict(id=i,type=t,position=p,**kw)


def fill(c):
    return {"fill":c,"stroke":c,"stroke_width":0}


def line(i,a,b,c=MUTED):
    return obj(i,"line",[0,0],start=a,end=b,style={"stroke":c,"stroke_width":3})


def text(i,s,y,size=38,color=WHITE):
    return obj(i,"text",[-.35,y],text=s,font_id="dejavu_sans",size_px=size,align="center",style=fill(color))


def event(i,op,target,a,b,params):
    return dict(id=i,op=op,target_id=target,start_frame=a,end_frame=b,easing="linear",params=params)


def motion(kind):
    return dict(object_id="marker",kind=kind,start_frame=0,end_frame=N)


def scene(sid,title,subtitle,extra,marker,events,kind,variables=None,relations=None):
    return dict(schema_version="1.0",scene_id=sid,duration_frames=N,
                visual_goal=subtitle,claim_ids=[],style_id="demo",camera={"type":"fixed"},
                objects=[text("title",title,5.9,40),text("subtitle",subtitle,4.9,30,MUTED),
                         *extra,obj("marker","circle",marker,radius=.24,style=fill(GOLD),z_index=3),
                         text("footer","SCHEMATIC MOTION", -4.5,30,MUTED)],
                variables=variables or [],relations=relations or [],events=events,
                expected_motion=[motion(kind)],required_capabilities=["geometry","continuous_motion","text"])


def graphs():
    yield scene("translation","01 / TRANSLATION","Position changes along a line.",
                [line("track",[-2.4,0],[1.8,0]),line("start",[-2.4,-.35],[-2.4,.35]),
                 line("end",[1.8,-.35],[1.8,.35])],[-2.4,0],
                [event("travel","move","marker",0,N,{"from":[-2.4,0],"to":[1.8,0]})],"move")
    ring=[[-.35+1.8*math.cos(2*math.pi*i/96),1.8*math.sin(2*math.pi*i/96)] for i in range(97)]
    yield scene("orbit","02 / ORBIT","Angle changes; radius is fixed.",
                [obj("ring","polyline",[0,0],points=ring,style={"stroke":CYAN,"stroke_width":4}),
                 obj("center","circle",[-.35,0],radius=.09,style=fill(WHITE))],[1.45,0],
                [event("turn","animate_variable","theta",0,N,{"from":0,"to":2*math.pi})],"orbit",
                [dict(id="theta",initial=0,min=0,max=2*math.pi)],
                [dict(type="orbit",child="marker",center="center",angle_var="theta",radius=1.8)])
    points=[[-2.4,-1.5],[-1.4,1.8],[.25,-1.2],[1.8,1.6]]
    yield scene("path","03 / PATH","A point follows a defined route.",
                [obj("route","polyline",[0,0],points=points,style={"stroke":CYAN,"stroke_width":5})],points[0],
                [event("follow","animate_variable","progress",0,N,{"from":0,"to":1})],"path",
                [dict(id="progress",initial=0,min=0,max=1)],
                [dict(type="follow_path",target="marker",path_id="route",progress_var="progress")])
    yield scene("combined","04 / COMPOSITION","Motion can be combined in stages.",
                [line("axis_x",[-2.3,-1.5],[1.8,-1.5]),line("axis_y",[-2.3,-1.5],[-2.3,2.0]),
                 obj("box","rect",[.55,.5],width=2.5,height=1.5,style={"stroke":CYAN,"stroke_width":3},opacity=.3)],
                [-2.3,-1.5],
                [event("across","move","marker",0,N//2,{"from":[-2.3,-1.5],"to":[1.5,-1.5]}),
                 event("up","move","marker",N//2,N,{"from":[1.5,-1.5],"to":[1.5,1.8]})],"move")


def make(out,revision):
    out.mkdir(parents=False)
    template=json.loads((ROOT/"examples/contracts/orbit-v1.json").read_bytes())
    font=FONT.read_bytes()
    asset=dict(asset_id="dejavu_sans",relative_path="fonts/dejavu.ttf",media_type="font/ttf",kind="font",
        byte_count=len(font),sha256=hashlib.sha256(font).hexdigest(),provenance="Ubuntu fonts-dejavu-core system font",
        creator="DejaVu contributors",license_id="Bitstream Vera and DejaVu font terms",
        license_revision="distribution package copyright",license_ref="https://dejavu-fonts.github.io/License.html",
        allowed_use="development",review_status="approved",approval_evidence_id="dev_font_review")
    entries=[]
    for s in graphs():
        sid=s["scene_id"]
        j=copy.deepcopy(template)
        j.update(job_id="integration_"+sid,budget_id="pilot_math_2d_v1",renderer_commit=revision,
                 rights_manifest_ref="synthetic_motion_rights",asset_manifest=[asset],scenes=[s])
        path=out/(sid+".json");save(path,j)
        entries.append({"file":path.name,"sha256":sha(path),
                        "oracle":dict(object_id="marker",color=[244,196,78],safe_box=[20,45,225,388],
                                      start_frame=0,end_frame=N,kind="translate",min_pixels=70,max_pixels=300,
                                      min_excursion=20)})
    # Low-level deterministic synthetic test tones, not narration or music.
    audio=out/"test_audio.wav"
    with wave.open(str(audio),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
        for freq in (220,275,330,385):
            total=N*1600
            data=array("h",(round(5000*min(1,i/2400,(total-1-i)/2400)*math.sin(2*math.pi*freq*i/48000))
                            for i in range(total)))
            if sys.byteorder!="little":data.byteswap()
            w.writeframes(data.tobytes())
    save(out/"bundle.json",dict(schema_version=1,scope="synthetic_development",renderer_commit=revision,
        scenes=entries,audio={"file":audio.name,"sha256":sha(audio),"kind":"synthetic_test_tones"},final_pad_samples=0))
    save(out/"rights.json",{"scope":"development_only","geometry":"Original procedural examples; schematic, not scientific simulation.",
                            "audio":"Original synthetic test tones; not speech.","font":asset,"production_approved":False})
    print("SYNTHETIC_BUNDLE",len(entries)*N,"frames",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("revision")
    a=p.parse_args();make(a.out,a.revision)
