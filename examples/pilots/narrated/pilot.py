"""Fresh native Manim scene driven by verified extended narration.
Development only: model-predicted word timing, explicit lexical identity.
"""
import argparse
import copy
import json
import math
import re
import wave
import runpy
import subprocess
from fractions import Fraction
from pathlib import Path

from animation_studio.timeline.align import predicted_from_map
from animation_studio.timeline.compile import compile_timeline,nearest
from animation_studio.captions.layout import FontMeasure,layout,export_ass,export_srt
from animation_studio.runtime.manifest import digest,encode
from animation_studio.runtime.store import RunStore
from animation_studio.contracts.semantic import validate
from animation_studio.engines.manim_ce.compiler import check_scene

ROOT=Path(__file__).resolve().parents[3]
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FF="/usr/bin/ffmpeg";FP="/usr/bin/ffprobe"
SCALE=.84;DX=-.35;DY=1.2
CX=-.25;CY=2.8;GY=-1.65;R=1.45;X0=-3.20;X1=2.65

def phase_plan(timeline):
    n=timeline["duration_frames"]
    if not 450<=n<=600:raise ValueError("PILOT_DURATION")
    w={v["word_id"]:v for v in timeline["scenes"][0]["local"]["word_intervals"]}
    def at(wid,edge):return nearest(w[wid][edge+"_sample"])
    # First turn explains height; two further revolutions explain the periodic plot.
    knots=[(0,0),(at("w003","start"),0),(at("w007","end"),math.pi/4),
           (at("w010","start"),math.pi/4),(at("w010","end"),math.pi/2),
           (at("w013","start"),3*math.pi/2),(at("w014","end"),2*math.pi),
           (at("w015","start"),2*math.pi),(at("w032","end"),4*math.pi),
           (at("w033","start"),4*math.pi),(at("w040","end"),6*math.pi)]
    if knots[-1][0]<n:knots.append((n,6*math.pi))
    if knots[-1][0]!=n or not all(a[0]<b[0] and a[1]<=b[1] for a,b in zip(knots,knots[1:])):
        raise ValueError("PHASE_ANCHOR_SPAN")
    return knots

def phase_at(knots,i):
    for (a,x),(b,y) in zip(knots,knots[1:]):
        if a<=i<=b:return x+(y-x)*(i-a)/(b-a)
    raise ValueError("FRAME_OUTSIDE_PLAN")

def world(p):
    return [p[0]*SCALE+DX,p[1]*SCALE+DY]
def graph_point(u):
    # u=0..1 spans TWO full sine periods, so the marker never jumps backward.
    return world([X0+(X1-X0)*u,GY+R*math.sin(4*math.pi*u)])

def build_scene(original,timeline):
    s=copy.deepcopy(original);knots=phase_plan(timeline);n=timeline["duration_frames"]
    s["scene_id"]="narrated_sine";s["duration_frames"]=n
    s["visual_goal"]="Show the normalized height of a rotating point, then plot two corresponding sine periods."
    graph={"baseline","axis","curve","wave_dot","phase0","phase1","phase2"}
    s["objects"]=[o for o in s["objects"] if o["id"] not in {"takeaway","footer"}]
    for o in s["objects"]:
        o["position"]=world(o["position"])
        for k in ("start","end"):
            if k in o:o[k]=[v*SCALE for v in o[k]]
        if "points" in o:o["points"]=[[v*SCALE for v in p] for p in o["points"]]
        if "radius" in o:o["radius"]*=SCALE
        if "size_px" in o:o["size_px"]=round(o["size_px"]*SCALE)
        if o["id"] in graph:o["opacity"]=0
        if o["id"]=="curve":
            o["points"]=[[X0*SCALE+(X1-X0)*SCALE*i/120,
                          (GY+R*math.sin(4*math.pi*i/120))*SCALE] for i in range(121)]
        if o["id"]=="phase1":o["text"]="2pi"
        if o["id"]=="phase2":o["text"]="4pi"
    s["variables"]=[{"id":"theta","initial":0,"min":0,"max":6*math.pi}]
    s["relations"]=[r for r in s["relations"] if r["type"]=="orbit"]
    s["relations"][0]["radius"]*=SCALE
    s["events"]=[]
    def add(op,target,a,b,x,y):
        if not a<b:raise ValueError("EVENT_SPAN")
        s["events"].append({"id":f"event_{len(s['events']):03d}","op":op,"target_id":target,
          "start_frame":a,"end_frame":b,"params":{"from":x,"to":y},"easing":"linear"})
    for (a,x),(b,y) in zip(knots,knots[1:]):
        if x!=y:
            add("animate_variable","theta",a,b,x,y);add("rotate","arm",a,b,x,y)
    gstart,gend=knots[7][0],knots[8][0]
    repeat,rend=knots[9][0],knots[10][0]
    for name in sorted(graph):add("fade",name,gstart,min(gstart+12,gend),0,1)
    # Integer-frame chords approximate the independent analytic phase oracle.
    for start,end,u0,u1 in ((gstart,gend,0,.5),(repeat,rend,.5,1)):
        steps=min(32,end-start)
        if steps<12:raise ValueError("GRAPH_SPAN_TOO_SHORT")
        cuts=[start+((end-start)*i+steps//2)//steps for i in range(steps+1)]
        for a,b in zip(cuts,cuts[1:]):
            add("move","wave_dot",a,b,graph_point(u0+(u1-u0)*(a-start)/(end-start)),
                graph_point(u0+(u1-u0)*(b-start)/(end-start)))
    s["expected_motion"]=[{"object_id":name,"kind":kind,"start_frame":a,"end_frame":b} for name,kind,a,b in
                         (("orbit_dot","orbit",knots[1][0],rend),("arm","rotate",knots[1][0],rend),("wave_dot","move",gstart,rend))]
    if len(s["events"])>128:raise ValueError("EVENT_BUDGET")
    return s

def checked_run(args,cwd=None,timeout=120):
    subprocess.run(args,cwd=cwd,check=True,timeout=timeout,stdin=subprocess.DEVNULL)

def loudness(path,pre_filter=""):
    prefix=pre_filter+"," if pre_filter else ""
    result=subprocess.run([FF,"-hide_banner","-nostats","-nostdin","-threads","2","-i",str(path),
        "-map","0:a:0","-af",prefix+"loudnorm=I=-16:TP=-2:LRA=11:print_format=json","-f","null","-"],
        capture_output=True,text=True,check=True,timeout=30)
    match=re.search(r'\{\s*"input_i"\s*:.*?\}',result.stderr,re.S)
    if not match:raise ValueError("LOUDNESS_REPORT_MISSING")
    report=json.loads(match.group())
    for k in ("input_i","input_tp","input_lra","input_thresh","target_offset"):
        if not math.isfinite(float(report[k])):raise ValueError("LOUDNESS_NONFINITE")
    return report

def master_filter(pad,samples,measured):
    if type(pad) is not int or not 0<=pad<1600 or type(samples) is not int or not 720000<=samples<=960000:
        raise ValueError("MASTER_GRID")
    keys={"measured_I":"input_i","measured_TP":"input_tp","measured_LRA":"input_lra",
          "measured_thresh":"input_thresh","offset":"target_offset"}
    values=[]
    for k,source in keys.items():
        v=float(measured[source])
        if not math.isfinite(v):raise ValueError("LOUDNESS_NONFINITE")
        values.append(k+"="+str(v))
    prefix=(f"apad=pad_len={pad}," if pad else "")+f"atrim=end_sample={samples}"
    # Loudnorm can produce different packet timestamps; regenerate from sample indices.
    return prefix+",loudnorm=I=-16:TP=-2:LRA=11:linear=false:"+":".join(values)+\
        f",aresample=48000,atrim=end_sample={samples},asetpts=N/SR/TB"

def prepare(artifact,out,revision):
    out.mkdir(parents=True)
    wav=artifact/"audio/narration.wav";manifest=artifact/"audio/manifest.json"
    mapping=json.loads((ROOT/"examples/pilots/narrated/lexical-map.json").read_bytes())
    speech=predicted_from_map(wav,json.loads(manifest.read_bytes()),mapping)
    if not 15*48000<=speech.sample_count<=20*48000:raise ValueError("SPOKEN_DURATION")
    timeline=compile_timeline([{"scene_id":"narrated_sine","speech":speech,"events":[]}])
    base=out/"original_geometry"
    runpy.run_path(str(ROOT/"examples/pilots/sine_cycle.py"))["prepare"](ROOT/"examples/contracts/orbit-v1.json",base,revision)
    job=json.loads((base/"job.json").read_bytes())
    job["job_id"]="narrated_visual";job["scenes"]=[build_scene(job["scenes"][0],timeline)]
    # Use the qualified silent visual adapter; mux real audio afterward.
    raw=json.dumps(job,sort_keys=True,indent=2).encode()+b"\n"
    checked=validate(raw);check_scene(checked.job.as_dict()["scenes"][0])
    (out/"job.json").write_bytes(raw)
    measure=FontMeasure(FONT);captions=layout(speech,measure.width)
    if captions["warnings"]:raise ValueError("CAPTION_WARNINGS_"+str(captions["warnings"]))
    if captions["frame_count"]!=timeline["duration_frames"]:raise ValueError("CAPTION_GRID")
    for name,data in (("captions.ass",export_ass(captions)),("captions.srt",export_srt(captions))):
        (out/name).write_text(data,encoding="utf-8")
    for name,data in (("captions.json",captions),("timeline.json",timeline),("phase.json",phase_plan(timeline))):
        (out/name).write_text(json.dumps(data,indent=2)+"\n")
    (out/"input.json").write_text(json.dumps({"revision":revision,"audio_sha256":speech.audio_sha256,
        "manifest_sha256":digest(manifest.read_bytes()),"lexical_map_sha256":digest(encode(mapping)),
        "speech_samples":speech.sample_count,"final_pad_samples":timeline["final_silence_samples"],
        "frame_count":timeline["duration_frames"],"font_sha256":measure.sha256,"timing_method":"predicted",
        "production_approved":False},indent=2)+"\n")
    print("N04_PREPARED",len(job["scenes"][0]["events"]),"events",timeline["duration_frames"],"frames",flush=True)

def verify(artifact,inputs,work,out):
    import numpy as np
    from PIL import Image
    out.mkdir()
    meta=json.loads((inputs/"input.json").read_bytes());knots=json.loads((inputs/"phase.json").read_bytes())
    captions=json.loads((inputs/"captions.json").read_bytes());n=meta["frame_count"]
    wav=artifact/"audio/narration.wav";assert digest(wav.read_bytes())==meta["audio_sha256"]
    with RunStore(work,"narrated_visual") as store:
        assert store.verify()["succeeded"]==1
        silent=store.output_path("render_scene","video")
        worker=json.loads(store.output_path("render_scene","report").read_bytes())
        assert worker["sha256"]==digest(silent.read_bytes()) and worker["frame_count"]==n
        width,height=worker["width"],worker["height"]
        assert (width,height) in {(540,960),(1080,1920)}
        scale=width//540
        for name in ("captions.ass","captions.srt","captions.json","timeline.json","phase.json","job.json","input.json"):
            (out/name).write_bytes((inputs/name).read_bytes())
        (out/"font-copyright.txt").write_bytes((inputs/"original_geometry"/"font-copyright.txt").read_bytes())
        (out/"rights.json").write_text(json.dumps({"scope":"development only","voice":"Kokoro ONNX af_heart; commercial provenance unresolved",
            "visual":"original procedural geometry; see source sine_cycle.py and current job","font":"DejaVu Sans; copyright file attached",
            "reference":"https://openstax.org/books/algebra-and-trigonometry-2e/pages/8-1-graphs-of-the-sine-and-cosine-functions",
            "production_approved":False},indent=2)+"\n")
        final=out/"narrated.mp4"
        pad=meta["final_pad_samples"];assert 0<=pad<1600
        prefix=(f"apad=pad_len={pad}," if pad else "")+f"atrim=end_sample={n*1600}"
        measured=loudness(wav,prefix)
        af=master_filter(pad,n*1600,measured)
        checked_run([FF,"-v","error","-nostdin","-threads","2","-filter_threads","2","-i",str(silent.resolve()),
          "-i",str(wav.resolve()),"-map","0:v:0","-map","1:a:0","-vf","ass=captions.ass","-af",af,
          "-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-ac","1","-b:a","128k",
          "-movie_timescale","48000","-movflags","+faststart","narrated.mp4"],out)
    streams=json.loads(subprocess.check_output([FP,"-v","error","-show_streams","-of","json",str(final)]))["streams"]
    v=next(s for s in streams if s["codec_type"]=="video");a=next(s for s in streams if s["codec_type"]=="audio")
    assert (v["width"],v["height"],v["nb_frames"],v["avg_frame_rate"],v["sample_aspect_ratio"],v["pix_fmt"],v["codec_name"])==(width,height,str(n),"30/1","1:1","yuv420p","h264")
    assert a["sample_rate"]=="48000" and a["channels"]==1 and Fraction(a["time_base"])*int(a["duration_ts"])==Fraction(n,30)
    checked_run([FF,"-v","error","-xerror","-i",str(final),"-f","null","-"])
    mastered=loudness(final)
    assert -17<=float(mastered["input_i"])<=-15 and float(mastered["input_tp"])<=-1,(mastered,"A16_LOUDNESS")
    with wave.open(str(wav),"rb") as pcm:
        original=np.frombuffer(pcm.readframes(pcm.getnframes()),dtype="<i2").astype(np.float64)
    decoded=np.frombuffer(subprocess.check_output([FF,"-v","error","-nostdin","-i",str(final),"-map","0:a:0",
        "-f","s16le","-c:a","pcm_s16le","pipe:1"],timeout=30),dtype="<i2").astype(np.float64)
    assert len(original)==meta["speech_samples"] and n*1600<=len(decoded)<=n*1600+1023
    length=1<<(len(original)+len(decoded)-1).bit_length()
    cross=np.fft.irfft(np.fft.rfft(decoded,n=length)*np.conj(np.fft.rfft(original,n=length)),n=length)
    lag=int(cross.argmax());lag=lag-length if lag>length//2 else lag
    corr=float(np.corrcoef(original,decoded[:len(original)])[0,1])
    assert abs(lag)<=48 and corr>=.95,(lag,corr,"AUDIO_CONTENT_SHIFT")
    audio_report={"before":measured,"after_aac":mastered,"intended_samples":n*1600,"decoded_samples":len(decoded),
        "original_samples":len(original),"lag_samples":lag,"waveform_correlation":corr,
        "loudness_target":"-16 LUFS +/-1; true peak <= -1 dBTP","method":"two-pass dynamic loudnorm; exact sample PTS; post-AAC measurement",
        "scope":"technical comparison; not listening approval"}
    (out/"audio-quality.json").write_text(json.dumps(audio_report,indent=2)+"\n")

    pts=json.loads(subprocess.check_output([FP,"-v","error","-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp","-of","json",str(final)]))["frames"]
    assert len(pts)==n and all(Fraction(int(x["best_effort_timestamp"]))*Fraction(v["time_base"])==Fraction(i,30) for i,x in enumerate(pts))
    def screen(p):return (269.5+60*p[0],479.5-60*p[1])
    def marker(f,lo,hi):
        r,g,b=f[lo:hi].transpose(2,0,1)
        yy,xx=np.nonzero((r>170)&(g>120)&(g<235)&(b<125))
        assert len(xx)>10
        return float(xx.mean()),float(yy.mean()+lo)
    proc=subprocess.Popen([FF,"-v","error","-threads","2","-i",str(final),"-map","0:v:0","-pix_fmt","rgb24","-threads","2","-f","rawvideo","pipe:1"],stdout=subprocess.PIPE)
    errors=[];graph_errors=[];active=0;sample_frames=[];native_bounds=[];caption_bounds=[]
    gstart,gend=knots[7][0],knots[8][0]
    sample_ids={knots[1][0],knots[4][0],knots[5][0],(gstart+gend)//2,(knots[9][0]+knots[10][0])//2,n-1}
    try:
        for i in range(n):
            raw=proc.stdout.read(width*height*3);assert len(raw)==width*height*3
            native=np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3)
            # Native visible-foreground gate and caption interior bounds (no widening for HD).
            foreground=(native[:,:,0]>40)|(native[:,:,1]>48)|(native[:,:,2]>56)
            rows=np.flatnonzero(foreground.any(axis=1));cols=np.flatnonzero(foreground.any(axis=0))
            assert len(rows) and len(cols)
            b=[int(cols[0]),int(rows[0]),int(cols[-1]),int(rows[-1])]
            assert 40*scale<=b[0] and b[2]<=450*scale and 90*scale<=b[1] and b[3]<=775*scale,(i,b,"SAFE_AREA")
            native_bounds.append(b)
            text_roi=native[665*scale:770*scale]
            bright=text_roi.min(axis=2)>170
            on=any(c["start_frame"]<=i<c["end_frame"] for c in captions["cues"])
            assert bool(bright.any())==on,(i,"NATIVE_CAPTION")
            if on:
                yy,xx=np.nonzero(bright)
                cb=[int(xx.min()),int(yy.min()+665*scale),int(xx.max()),int(yy.max()+665*scale)]
                assert 45*scale<=cb[0] and cb[2]<450*scale and 665*scale<=cb[1] and cb[3]<765*scale,(i,cb)
                caption_bounds.append(cb)
            f=native if scale==1 else np.asarray(Image.fromarray(native).resize((540,960),Image.Resampling.BOX))
            theta=phase_at(knots,i)
            expected=screen(world([CX+R*math.cos(theta),CY+R*math.sin(theta)]))
            errors.append(math.dist(marker(f,170,380),expected))
            if i>=gstart+12:
                u=(theta-2*math.pi)/(4*math.pi)
                graph_errors.append(math.dist(marker(f,410,650),screen(graph_point(u))))
            roi=f[665:770];white=(roi.min(axis=2)>170)
            expected_caption=any(c["start_frame"]<=i<c["end_frame"] for c in captions["cues"])
            assert bool(white.any())==expected_caption,(i,expected_caption)
            if expected_caption:
                yy,xx=np.nonzero(white);assert 45<=xx.min() and xx.max()<450 and yy.min()+665>=665 and yy.max()+665<765
                active+=1
            if i in sample_ids:sample_frames.append(Image.fromarray(f.copy()).resize((270,480)))
        assert proc.stdout.read(1)==b"" and proc.wait(timeout=10)==0
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    assert max(errors)<=2.0,(max(errors),"circle")
    assert graph_errors and max(graph_errors)<=2.0,(max(graph_errors),"graph")
    sheet=Image.new("RGB",(270*len(sample_frames),480))
    for i,im in enumerate(sample_frames):sheet.paste(im,(270*i,0))
    sheet.save(out/"contact.jpg",quality=90)
    def combined(bounds):
        return [min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds)]
    report={"scope":"fresh native Manim visual plus extended real speech and mastered captions; development candidate","source_commit":meta["revision"],
      "width":width,"height":height,"native_foreground_bounds":combined(native_bounds),"native_caption_bounds":combined(caption_bounds),
      "native_safe_area_all_frames":"PASS","audio_quality":audio_report,
      "video_sha256":digest(final.read_bytes()),"audio_sha256":meta["audio_sha256"],"frame_count":n,"duration_seconds":n/30,
      "speech_seconds":meta["speech_samples"]/48000,"final_pad_samples":pad,
      "timing_method":"predicted","independent_acoustic_alignment":"NOT_RUN","human_playback":"NOT_RUN",
      "production_approved":False,"commercial_voice_release":"BLOCKED","video_pts":"PASS","full_decode":"PASS",
      "caption_presence_all_frames":"PASS","active_caption_frames":active,"word_count":sum(len(c["word_ids"]) for c in captions["cues"]),
      "max_orbit_marker_error_px":max(errors),"max_graph_marker_error_px":max(graph_errors),"worker":worker}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print("N04_NARRATED="+json.dumps(report,sort_keys=True))
    for p in sorted(out.iterdir()):print(digest(p.read_bytes())+"  "+p.name)

if __name__=="__main__":
    p=argparse.ArgumentParser();sp=p.add_subparsers(dest="cmd",required=True)
    x=sp.add_parser("prepare");x.add_argument("artifact",type=Path);x.add_argument("out",type=Path);x.add_argument("revision")
    y=sp.add_parser("verify")
    for k in ("artifact","inputs","work","out"):y.add_argument(k,type=Path)
    a=p.parse_args()
    if a.cmd=="prepare":prepare(a.artifact,a.out,a.revision)
    else:verify(a.artifact,a.inputs,a.work,a.out)
