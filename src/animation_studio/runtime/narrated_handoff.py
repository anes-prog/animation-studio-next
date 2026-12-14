"""Render a bounded synthetic phrase-timed handoff, no live or private-mode execution."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import wave

from ..contracts.semantic import validate, resource, EXTENDED_BUDGET_ID, EXTENDED_MAX_FRAMES
from ..engines.manim_ce.supervisor import execute, scratch_bytes
from ..engines.duration import valid_scene_frames, MIN_VIDEO_FRAMES, MAX_VIDEO_FRAMES
from ..engines.router import engine_entry,field_spec,bind_physics,admit_v1,render_scene,inspect_field
from ..engines.registry import scene_engine
from ..engines.manim_ce.compiler import check_scene
from ..engines.manim_ce.fonts import verify_font
from ..runtime.store import RunStore
from ..runtime.manifest import encode,digest,decode
from ..media.ffmpeg import Segment,assemble
from ..media.probe import require,local_file,video_grid,run
from ..media.verify import sha256_file,full_decode
from ..captions.layout import FontMeasure,phrase_cues,export_ass,export_srt,tokens
from ..quality.inspect import Expectation,decode_samples,inspect_samples,sample_indices,contact_sheet

SPF=1600
# Speech phrases may be longer than a single caption; caption sub-cues retain 4.5s cap.
MAX_PHRASE_SAMPLES=240000


def valid_phrase_samples(n, declared):
    return type(n) is int and type(declared) is int and 24000<=n<=MAX_PHRASE_SAMPLES and n==declared
LOCK="768014becc4a9db7261d2192ada9687f1c8c192c183ac6955e733f92a1d3afc6"
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
ID=re.compile(r"[a-z][a-z0-9_]{0,39}")


def read_json(p):
    p=local_file(p)
    require(p.stat().st_size<=2_000_000,"NARRATED_INPUT_SIZE")
    return decode(p.read_bytes())


def nearest(n):return (n+SPF//2)//SPF


def resolve(root,name,h):
    require(isinstance(name,str) and re.fullmatch(r"[a-z0-9_-]{1,64}\.(wav|json)",name) is not None,"NARRATED_LEAF")
    p=local_file(root/name)
    require(p.parent==root and sha256_file(p)==h,"NARRATED_IDENTITY")
    return p


def prepare(manifest,revision):
    """Full admission, actual phrase WAV durations, exact scene/event/caption grid."""
    manifest=local_file(manifest);root=manifest.parent
    m=read_json(manifest)
    require(set(m)=={"schema_version","scope","renderer_commit","plan_sha256","scenes","phrase_pause_samples"} and
            m["schema_version"]==1 and m["scope"]=="synthetic_phrase_handoff" and
            m["renderer_commit"]==revision and re.fullmatch(r"[a-f0-9]{40}",revision) and
            re.fullmatch(r"[a-f0-9]{64}",m["plan_sha256"]),"NARRATED_MANIFEST")
    require(isinstance(m["scenes"],list) and 3<=len(m["scenes"])<=5,"NARRATED_SCENE_COUNT")
    pause=m["phrase_pause_samples"]
    require(type(pause) is int and 0<=pause<=28800,"AUTHORED_PAUSE_BUDGET")
    measure=FontMeasure(FONT);jobs=[];seen=set();scene_ids=set();words=set();pcm=[];cursor=0
    for i,e in enumerate(m["scenes"]):
        engine=engine_entry(e);is_vtk=engine.id=="vtk_3d"
        physics=None;spec=None
        if is_vtk:
            sid=e["scene_id"];require(isinstance(sid,str) and ID.fullmatch(sid),"VTK_SCENE_ID")
            job_id="vtk_"+digest(encode({"scene_id":sid,"spec":e["engine_spec"]}))[:24]
            j={"budget_id":"pilot_math_2d_v1"};s=None
        else:
            raw=resolve(root,e["job_file"],e["job_sha256"]).read_bytes()
            checked=validate(raw).job;j=checked.as_dict()
            require(j["project_id"]=="synthetic" and j["mode"]=="fixture" and j["audio_mode"]=="silent"
                    and j["renderer_commit"]==revision and len(j["scenes"])==1
                    and j["budget_id"] in ("pilot_math_2d_v1",EXTENDED_BUDGET_ID),"NARRATED_FIXTURE_ONLY")
            s=deepcopy(j["scenes"][0]);sid=s["scene_id"];job_id=checked.job_id
        require(job_id not in seen and sid not in scene_ids,"NARRATED_DUPLICATE_SCENE")
        seen.add(job_id);scene_ids.add(sid);start=cursor;phrases=[]
        require(isinstance(e["phrases"],list) and 2<=len(e["phrases"])<=8,"PHRASE_COUNT")
        for p in e["phrases"]:
            require(set(p)=={"segment_id","text","word_ids","wav_file","wav_sha256","text_sha256","model_manifest_file","model_manifest_sha256"},"PHRASE_FIELDS")
            require(ID.fullmatch(p["segment_id"]) and digest(p["text"].encode())==p["text_sha256"],"PHRASE_IDENTITY")
            ws=tokens(p["text"]);wids=p["word_ids"]
            require(isinstance(wids,list) and len(ws)==len(wids) and 2<=len(ws)<=20
                    and all(isinstance(w,str) and ID.fullmatch(w) for w in wids)
                    and len(set(wids))==len(wids) and not words.intersection(wids),"PHRASE_WORDS")
            words.update(wids)
            audio=resolve(root,p["wav_file"],p["wav_sha256"])
            voice=read_json(resolve(root,p["model_manifest_file"],p["model_manifest_sha256"]))
            require(voice["segment_id"]==p["segment_id"] and voice["text"]==p["text"] and voice["word_ids"]==wids and
                    voice["text_sha256"]==p["text_sha256"] and voice["resampled"]["sha256"]==p["wav_sha256"]
                    and voice["model_sha256"]=="beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a"
                    and voice["voice_pack_sha256"]=="bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"
                    and voice["voice_id"]=="af_heart","VOICE_MANIFEST_IDENTITY")
            with wave.open(str(audio),"rb") as w:
                n=w.getnframes()
                require((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype())==(48000,1,2,"NONE")
                        and valid_phrase_samples(n,voice["resampled"]["sample_count"]),"PHRASE_AUDIO_GRID")
                b=w.readframes(n+1);require(len(b)==2*n,"PHRASE_TRUNCATED")
            a=cursor;cursor+=n;pcm.append(b);speech_end=cursor
            if pause:
                pcm.append(b"\x00\x00"*pause);cursor+=pause
            phrases.append(dict(segment_id=p["segment_id"],word_ids=wids,text=p["text"],start_sample=a,speech_end_sample=speech_end,end_sample=cursor,authored_pause_samples=pause,
                  wav_sha256=p["wav_sha256"]))
        f0=nearest(start);f1=(cursor+1599)//1600 if i==len(m["scenes"])-1 else nearest(cursor)
        n=f1-f0
        require(valid_scene_frames(n,j["budget_id"],engine=engine.id) and f1<=MAX_VIDEO_FRAMES,"NARRATED_SCENE_DURATION")
        byid={p["segment_id"]:p for p in phrases}
        require(len(byid)==len(phrases),"DUPLICATE_PHRASE")
        if is_vtk:
            spec=field_spec(e["engine_spec"],n);new=None;oracle=None
            indices=sorted({round(k*(n-1)/4) for k in range(5)})
        else:
            anchors=e["event_anchors"]
            require(isinstance(anchors,list) and len(anchors)==len(s["events"])*2,"PHRASE_ANCHORS")
            if engine.id=="physics_scipy":
                require(not anchors,"PHYSICS_NO_AUTHORED_ANCHORS")
                s,physics=bind_physics(s,e["engine_spec"],n)
            else:
                byedge={}
                for a in anchors:
                    require(set(a)=={"event_id","edge","segment_id"} and a["edge"] in ("start","end")
                            and a["segment_id"] in byid,"PHRASE_ANCHOR")
                    k=(a["event_id"],a["edge"]);require(k not in byedge,"DUPLICATE_ANCHOR")
                    byedge[k]=nearest(byid[a["segment_id"]][a["edge"]+"_sample"])-f0
                require(set(byedge)=={(x["id"],edge) for x in s["events"] for edge in ("start","end")},"ANCHOR_COVERAGE")
                boundaries={}
                for x in s["events"]:
                    for edge in ("start","end"):
                        k=edge+"_frame";old=x[k];new=byedge[(x["id"],edge)]
                        require(old not in boundaries or boundaries[old]==new,"AMBIGUOUS_BOUNDARY")
                        boundaries[old]=new;x[k]=new
                    require(0<=x["start_frame"]<x["end_frame"]<=n,"PHRASE_EVENT_SPAN")
                for x in s["expected_motion"]:
                    for edge in ("start","end"):
                        k=edge+"_frame";require(x[k] in boundaries,"MOTION_BOUNDARY");x[k]=boundaries[x[k]]
            s["duration_frames"]=n;j["scenes"]=[s]
            new=encode(j);admit_v1(new,engine.id);verify_font(j)
            o=e["oracle"]
            require(set(o)=={"object_id","color","safe_box","kind","min_pixels","max_pixels","min_excursion"},"ORACLE_FIELDS")
            motion=[x for x in s["expected_motion"] if x["object_id"]==o["object_id"]]
            require(len(motion)==1,"ORACLE_MOTION")
            oracle=Expectation(object_id=o["object_id"],color=tuple(o["color"]),safe_box=tuple(o["safe_box"]),
                               start_frame=motion[0]["start_frame"],end_frame=motion[0]["end_frame"],
                               kind=o["kind"],min_pixels=o["min_pixels"],max_pixels=o["max_pixels"],min_excursion=o["min_excursion"])
            indices=sample_indices([oracle],n)
        cues=[]
        for k,p in enumerate(phrases):
            a=nearest(p["start_sample"])-f0;b=nearest(p["end_sample"])-f0
            require(0<=a<b<=n,"CAPTION_FRAME_SPAN")
            speech_end=nearest(p["speech_end_sample"])-f0
            for cue in phrase_cues(p["text"],p["word_ids"],measure.width,a,speech_end,b):
                cues.append({**cue,"segment_id":p["segment_id"],"wav_sha256":p["wav_sha256"],
                    "phrase_start_sample":p["start_sample"],"phrase_speech_end_sample":p["speech_end_sample"],
                    "phrase_end_sample":p["end_sample"]})
        jobs.append(dict(raw=new,job_id=job_id,scene_id=sid,frames=n,start_frame=f0,
                         cues=cues,oracle=oracle,indices=indices,engine=engine.id,engine_spec=spec,physics=physics))
    total=(cursor+1599)//1600
    require(MIN_VIDEO_FRAMES<=total<=MAX_VIDEO_FRAMES and sum(x["frames"] for x in jobs)==total,"NARRATED_TOTAL_DURATION")
    return jobs,pcm,cursor,total,m


def run_narrated(manifest,out,lock,revision,*,editorial_selection=None,vtk_python=None):
    require(sha256_file(lock)==LOCK,"PROFILE_LOCK")
    jobs,pcm,samples,total,m=prepare(manifest,revision)
    from .editorial import admission,candidate_job,compare_layout
    selection=admission(jobs,editorial_selection)
    out=Path(out).absolute()
    require(not out.exists() and not out.is_symlink() and out.parent.is_dir(),"NEW_RUN")
    budget=resource("budgets.example.json")
    require(shutil.disk_usage(out.parent).free>=budget["preflight"]["min_free_scratch_bytes"],"SCRATCH_PREFLIGHT")
    out.mkdir(mode=0o700);work=out/"workers";work.mkdir(mode=0o700)
    evidence=out/"evidence";evidence.mkdir(mode=0o700)
    wav=evidence/"narration.wav"
    with wave.open(str(wav),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(48000)
        for b in pcm:f.writeframes(b)
    segments=[];reports=[];all_cues=[]
    for i,j in enumerate(jobs):
        require(scratch_bytes(out)<.8*budget["budget"]["max_scratch_bytes"],"NARRATED_SCRATCH")
        with render_scene(j,work,lock,revision,vtk_python=vtk_python) as (worker,p):
            payload=j["raw"] if j["raw"] is not None else encode({"engine":j["engine"],"spec":j["engine_spec"]})
            require(sha256_file(p)==worker["sha256"],"WORKER_HASH")
            frames=decode_samples(p,width=1080,height=1920,count=j["frames"],indices=j["indices"])
            q=inspect_field(j["scene_id"],frames) if j["engine"]=="vtk_3d" else inspect_samples(j["scene_id"],frames,[j["oracle"]],j["frames"])
            from ..quality.composition import analyze_samples
            composition=analyze_samples(frames)
            if q["status"]!="NO_SAMPLED_ISSUES":
                # Preserve bounded, synthetic diagnostic evidence before failing closed.
                failure=evidence/("motion_failure_"+j["scene_id"]);failure.mkdir()
                (failure/"diagnostic.json").write_bytes(encode(q))
                (failure/"job.json").write_bytes(payload)
                (failure/"samples.ppm").write_bytes(contact_sheet(frames,j["indices"]))
                (failure/"worker.json").write_bytes(encode(worker))
                print(json.dumps({"motion_failure":q},sort_keys=True),flush=True)
                raise RuntimeError("MOTION_DIAGNOSTIC")
            name=f"scene_{i:02d}";folder=evidence/name;folder.mkdir()
            (folder/"job.json").write_bytes(payload)
            (folder/"composition.json").write_bytes(encode(composition))
            from ..quality.framing import propose_framing
            supports_relayout=scene_engine(j["engine"]).text_relayout
            framing=propose_framing(decode(j["raw"])["scenes"][0],composition) if supports_relayout else {"status":"NO_PROPOSAL","reason":"ENGINE_RELAYOUT_NOT_SUPPORTED"}
            (folder/"framing-proposal.json").write_bytes(encode(framing))
            (folder/"layout.json").write_bytes(encode(worker["layout"]))
            # Explicit development-only selection; never infer independent text IDs.
            relayout,repair_raw=candidate_job(j["raw"],worker["layout"],selection.get(j["scene_id"],())) if supports_relayout else ({"status":"NO_PROPOSAL","reason":"ENGINE_RELAYOUT_NOT_SUPPORTED"},None)
            (folder/"relayout-proposal.json").write_bytes(encode(relayout))
            repair_status="NOT_REQUESTED" if j["scene_id"] not in selection else "NO_CANDIDATE"
            if repair_raw is not None:
                require(scratch_bytes(out)<.6*budget["budget"]["max_scratch_bytes"],"EDITORIAL_SCRATCH")
                repaired=execute(repair_raw,work,lock,revision,resolution="final")
                repaired["engine"]=j["engine"]
                if j["engine"]=="physics_scipy":
                    repaired["physics_oracle"]=j["physics"]["oracle"];repaired["physics_binding"]=j["physics"]["binding"]
                rid=decode(repair_raw)["job_id"]
                with RunStore(work,rid) as repair_store:
                    rp=repair_store.output_path("render_scene","video")
                    require(sha256_file(rp)==repaired["sha256"],"EDITORIAL_WORKER_HASH")
                    rf=decode_samples(rp,width=1080,height=1920,count=j["frames"],indices=j["indices"])
                    rq=inspect_samples(j["scene_id"],rf,[j["oracle"]],j["frames"])
                    rc=analyze_samples(rf)
                    accepted=compare_layout(worker["layout"],repaired["layout"],relayout,rq) and not (set(rc["warnings"])-set(composition["warnings"]))
                    (folder/"repair-job.json").write_bytes(repair_raw)
                    (folder/"repair-review.json").write_bytes(encode({"candidate_worker":repaired,"motion":rq,"composition":rc,"accepted_for_development":accepted,"production_approved":False}))
                    if accepted:
                        selected=folder/"selected-silent.mp4"
                        shutil.copyfile(rp,selected)
                        require(sha256_file(selected)==repaired["sha256"],"EDITORIAL_COPY_HASH")
                        p=selected;worker=repaired;q=rq;composition=rc
                        repair_status="SELECTED_DEVELOPMENT"
                    else:repair_status="REJECTED_KEEP_ORIGINAL"
            (folder/"captions.ass").write_text(export_ass({"cues":j["cues"]}),encoding="utf-8")
            rendered=folder/"captioned.mp4"
            subprocess.run(["ffmpeg","-v","error","-nostdin","-n","-threads","2","-filter_threads","2",
                 "-i",str(p.resolve()),"-vf","ass=captions.ass","-an","-c:v","libx264","-preset","fast",
                 "-threads","2","-pix_fmt","yuv420p","-r","30","-fps_mode","cfr",str(rendered)],cwd=folder,check=True,timeout=180)
            video_grid(rendered,width=1080,height=1920,count=j["frames"])
            full_decode(rendered,"ffmpeg")
            # Sample actual encoded caption presence and safe ROI at the middle of each phrase.
            import numpy as np
            mids=[(x["start_frame"]+x["end_frame"])//2 for x in j["cues"]]
            caps={}
            for offset in range(0,len(mids),24):
                caps.update(decode_samples(rendered,width=1080,height=1920,count=j["frames"],indices=mids[offset:offset+24]))
            bounds=[]
            for k,buf in caps.items():
                rgb=np.frombuffer(buf,dtype=np.uint8).reshape(480,270,3)
                mask=rgb[332:383].min(axis=2)>170
                ys,xs=np.nonzero(mask)
                require(len(xs)>8 and xs.min()>=22 and xs.max()<225,"CAPTION_SAMPLE_ROI")
                bounds.append([int(xs.min()),int(ys.min()+332),int(xs.max()),int(ys.max()+332)])
            segments.append(Segment(rendered,j["frames"]))
            reports.append({"scene_id":j["scene_id"],"worker":worker,"motion":q,"composition":composition,"caption_samples":mids,"caption_bounds":bounds,
                            "captioned_sha256":sha256_file(rendered),"editorial_repair":repair_status})
        all_cues.extend({**c,"start_frame":c["start_frame"]+j["start_frame"],
            "end_frame":c["end_frame"]+j["start_frame"]} for c in j["cues"])
    media=assemble(segments,wav,evidence/"narrated.mp4",width=1080,height=1920,final_pad_samples=total*1600-samples)
    (evidence/"captions.srt").write_text(export_srt({"cues":all_cues}),encoding="utf-8")
    (evidence/"captions.json").write_bytes(encode(all_cues))
    report={"scope":"synthetic_phrase_timed_narrated_handoff","renderer_commit":revision,"plan_sha256":m["plan_sha256"],
            "manifest_sha256":sha256_file(manifest),"media":media,"scenes":reports,"word_count":sum(len(c["word_ids"]) for c in all_cues),
            "phrase_count":len({c["segment_id"] for c in all_cues}),"cue_count":len(all_cues),"voice":"locked Kokoro af_heart","timing":"actual phrase PCM boundaries; internal sub-cue timing estimated by character weights; no word-level acoustic claim","phrase_pause_samples":m["phrase_pause_samples"],
            "editorial_selection":selection,"narration_sha256":sha256_file(wav),"caption_check":"sampled each cue midpoint only","human_playback":"NOT_RUN","production_approved":False,"publication_allowed":False}
    (evidence/"report.json").write_bytes(encode(report));print(json.dumps(report,sort_keys=True),flush=True)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("manifest",type=Path);p.add_argument("out",type=Path)
    p.add_argument("lock",type=Path);p.add_argument("revision");p.add_argument("--development-probe",required=True,action="store_true")
    p.add_argument("--editorial-selection",type=Path)
    p.add_argument("--vtk-python",type=Path)
    a=p.parse_args();run_narrated(a.manifest,a.out,a.lock,a.revision,editorial_selection=read_json(a.editorial_selection) if a.editorial_selection else None,vtk_python=a.vtk_python)
