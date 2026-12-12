"""Frame-grid compiler. Authoring anchors are resolved before visual protocol validation."""
from dataclasses import asdict
from ..runtime.manifest import NodeSpec,digest,encode,identifier,node_input_digest
from .align import Speech,need

SPF=1600
MAX_FRAMES=2400

def nearest(sample):
    need(type(sample) is int and sample>=0,"SAMPLE_INDEX")
    return (sample+SPF//2)//SPF

def ceil_frame(sample):
    need(type(sample) is int and sample>=0,"SAMPLE_INDEX")
    return (sample+SPF-1)//SPF

def anchor_sample(anchor,speech):
    need(isinstance(anchor,dict),"ANCHOR_TYPE")
    if set(anchor)=={"word_id","edge","offset_samples"}:
        byid={w.word_id:w for w in speech.intervals}
        need(anchor["word_id"] in byid,"UNKNOWN_WORD_ANCHOR")
        edge=anchor["edge"];offset=anchor["offset_samples"]
        need(edge in ("start","end") and type(offset) is int and -48000<=offset<=48000,"ANCHOR_OFFSET")
        w=byid[anchor["word_id"]]
        value=(w.start_sample if edge=="start" else w.end_sample)+offset
    elif set(anchor)=={"fraction_ppm"}:
        p=anchor["fraction_ppm"]
        need(type(p) is int and 0<=p<=1000000,"SCENE_FRACTION")
        value=(speech.sample_count*p+500000)//1000000
    else:raise ValueError("ANCHOR_KEYS")
    need(0<=value<=speech.sample_count,"ANCHOR_OUT_OF_SCENE")
    return value

def compile_timeline(scenes):
    """One verified speech segment per scene; no implicit inter-scene padding.
    Internal boundaries nearest/half-up, final boundary ceil. Reject collapsed events.
    Input is a local authoring layer, not a new public protocol.
    """
    need(isinstance(scenes,(list,tuple)) and 0<len(scenes)<=64,"SCENE_COUNT")
    seen=set();all_words=set();cursor=0;result=[]
    for i,scene in enumerate(scenes):
        need(isinstance(scene,dict) and set(scene)=={"scene_id","speech","events"},"SCENE_KEYS")
        sid=scene["scene_id"];speech=scene["speech"];events=scene["events"]
        need(identifier(sid) and len(sid)<=40 and sid not in seen and isinstance(speech,Speech),"SCENE_ID")
        need(not (all_words&set(speech.word_ids)),"DUPLICATE_GLOBAL_WORD_ID")
        need(tuple(w.word_id for w in speech.intervals)==speech.word_ids,"UNRESOLVED_WORDS")
        seen.add(sid);all_words.update(speech.word_ids)
        start=cursor;end=start+speech.sample_count;cursor=end
        f0=nearest(start);f1=ceil_frame(end) if i==len(scenes)-1 else nearest(end)
        need(f0<f1<=MAX_FRAMES,"SCENE_FRAME_BOUNDS")
        need(isinstance(events,list) and len(events)<=128,"EVENT_COUNT")
        rendered=[];ids=set()
        for event in events:
            need(isinstance(event,dict) and set(event)=={"id","start","end"},"EVENT_KEYS")
            eid=event["id"]
            need(identifier(eid) and eid not in ids,"EVENT_ID");ids.add(eid)
            a=anchor_sample(event["start"],speech);b=anchor_sample(event["end"],speech)
            need(a<b,"EVENT_SAMPLE_SPAN")
            af=nearest(start+a);bf=nearest(start+b)
            need(f0<=af<bf<=f1,"EVENT_FRAME_SPAN")
            rendered.append({"id":eid,"start_sample":a,"end_sample":b,"start_frame":af-f0,"end_frame":bf-f0})
        local={"scene_id":sid,"segment_id":speech.segment_id,"text_sha256":digest(speech.text.encode()),
               "audio_sha256":speech.audio_sha256,"sample_count":speech.sample_count,"timing_source_sha256":speech.timing_source_sha256,
               "word_intervals":[asdict(w) for w in speech.intervals],"duration_frames":f1-f0,"events":rendered}
        result.append({"scene_id":sid,"start_sample":start,"end_sample":end,"start_frame":f0,"end_frame":f1,
                       "local":local,"local_sha256":digest(encode(local))})
    frames=ceil_frame(cursor);pad=frames*SPF-cursor
    need(0<=pad<SPF,"FINAL_PADDING")
    return {"sample_rate":48000,"fps_num":30,"fps_den":1,"samples_per_frame":SPF,"sample_count":cursor,
            "duration_frames":frames,"final_silence_samples":pad,"padded_sample_count":frames*SPF,"scenes":result,
            "production_approved":False}

def checkpoint_specs(timeline,visual_sha256_by_scene,*,schema_sha256,engine_commit,profile_lock_sha256,settings_sha256,seed):
    """Use local scene hashes; global offsets only affect assembly. These are planning
    specs, not render authorization. A changed boundary phase can legitimately
    change an adjacent scene's local duration/anchors and invalidate it."""
    def spec(name,obj,deps=()):
        d=node_input_digest(normalized_input_sha256=digest(encode(obj)),schema_sha256=schema_sha256,
            engine_commit=engine_commit,profile_lock_sha256=profile_lock_sha256,settings_sha256=settings_sha256,seed=seed)
        return NodeSpec(name,d,deps)
    from ..runtime.manifest import is_sha
    scenes=timeline["scenes"]
    need(set(visual_sha256_by_scene)=={x["scene_id"] for x in scenes} and all(is_sha(v) for v in visual_sha256_by_scene.values()),"VISUAL_IDENTITY")
    specs=[];quality=[]
    for x in scenes:
        sid=x["scene_id"];a="audio_"+sid;t="timeline_"+sid;r="render_"+sid;q="quality_"+sid
        local=x["local"]
        specs.extend([spec(a,{"audio_sha256":local["audio_sha256"],"sample_count":local["sample_count"]}),
          spec(t,local,(a,)),spec(r,{"visual_sha256":visual_sha256_by_scene[sid],"local_sha256":x["local_sha256"]},(t,)),
          spec(q,{"scene_id":sid},(r,))]);quality.append(q)
    specs.append(spec("assemble",timeline,tuple(quality)))
    return tuple(specs)
