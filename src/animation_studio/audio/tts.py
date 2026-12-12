"""Explicit local CPU speech adapter; no installation, downloads, or fake word intervals."""
import argparse
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import importlib.metadata as md
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import wave

RATE=24000
TARGET=48000
SEED=42
MODEL_SHA="496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4"
VOICE_SHA="0ab5709b8ffab19bfd849cd11d98f75b60af7733253ad0d67b12382a102cb4ff"
WORD=re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
ID=re.compile(r"[a-z][a-z0-9_]{0,63}")

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1048576),b""): h.update(chunk)
    return h.hexdigest()

def validate_segment(s):
    if set(s)!={"segment_id","text","word_ids"}: raise ValueError("SEGMENT_KEYS")
    if not isinstance(s["segment_id"],str) or not ID.fullmatch(s["segment_id"]): raise ValueError("SEGMENT_ID")
    text=s["text"]
    if not isinstance(text,str) or not 1<=len(text)<=400 or not re.fullmatch(r"[A-Za-z ',.!?;-]+",text): raise ValueError("TEXT_UNSUPPORTED")
    words=WORD.findall(text)
    ids=s["word_ids"]
    if not isinstance(ids,list) or len(words)!=len(ids) or not words or len(set(ids))!=len(ids) or any(not isinstance(i,str) or not ID.fullmatch(i) for i in ids):
        raise ValueError("WORD_IDS_MISMATCH")
    return words

def predicted_intervals(words,ids,tokens,native_count):
    """Sequential exact lexical identity only. Unknowns block anchors, never interpolate."""
    observed=[]
    for t in tokens:
        w=WORD.findall(t["text"])
        if len(w)>1:return [],list(ids)
        if w:observed.append((w[0],t.get("start_ts"),t.get("end_ts")))
    if [w.lower() for w,_,_ in observed]!=[w.lower() for w in words]:return [],list(ids)
    result=[]; unknown=[]; prior=0
    for wid,(_,start,end) in zip(ids,observed):
        if not all(type(x) in (int,float) and math.isfinite(x) for x in (start,end)):
            unknown.append(wid);continue
        a,b=[int((Decimal(str(x))*TARGET).to_integral_value(rounding=ROUND_HALF_UP)) for x in (start,end)]
        if not prior<=a<b<=native_count*2:
            unknown.append(wid);continue
        result.append({"word_id":wid,"start_sample":a,"end_sample":b,"method":"predicted","confidence":None})
        prior=b
    return result,unknown

def wav_info(path,rate):
    with wave.open(str(path),"rb") as f:
        if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())!=(1,2,rate,"NONE"):raise ValueError("WAV_FORMAT")
        n=f.getnframes(); raw=f.readframes(n+1)
        if len(raw)!=n*2 or not n:raise ValueError("WAV_SAMPLE_COUNT")
    import array
    pcm=array.array("h",raw)
    if os.sys.byteorder!="little":pcm.byteswap()
    peak=max(abs(x) for x in pcm)
    if peak==0 or peak>=32767:raise ValueError("SILENCE_OR_CLIPPING")
    rms=math.sqrt(sum(x*x for x in pcm)/n)/32768
    if rms<0.0001:raise ValueError("INAUDIBLE_RMS")
    return {"sha256":sha(path),"sample_rate":rate,"sample_count":n,"channels":1,"sample_width_bytes":2,"duration_seconds":n/rate,"peak_pcm":peak,"rms_dbfs":20*math.log10(rms)}

def synthesize(segment,assets,out,ffmpeg):
    words=validate_segment(segment)
    for name,digest in (("kokoro-v1_0.pth",MODEL_SHA),("af_heart.pt",VOICE_SHA)):
        path=assets/name
        if path.is_symlink() or not path.is_file() or sha(path)!=digest:raise ValueError("MODEL_OR_VOICE_HASH_MISMATCH")
    config=assets/"config.json"
    if config.is_symlink() or config.stat().st_size>100000:raise ValueError("CONFIG_INVALID")
    json.loads(config.read_bytes())
    # Force offline use before importing any native or model libraries.
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",TORCH_FORCE_WEIGHTS_ONLY_LOAD="1",CUDA_VISIBLE_DEVICES="")
    import numpy as np
    import torch
    import spacy
    from kokoro import KModel,KPipeline
    if md.version("kokoro")!="0.9.4" or md.version("torch")!="2.8.0+cpu" or md.version("misaki")!="0.9.4":raise ValueError("LIBRARY_VERSION_MISMATCH")
    if not spacy.util.is_package("en_core_web_sm"):raise ValueError("G2P_MODEL_MISSING")
    torch.set_num_threads(2);torch.set_num_interop_threads(1);torch.manual_seed(SEED);np.random.seed(SEED)
    model=KModel(repo_id="hexgrad/Kokoro-82M",config=str(config),model=str(assets/"kokoro-v1_0.pth")).to("cpu").eval()
    pipe=KPipeline(lang_code="a",repo_id="hexgrad/Kokoro-82M",model=model,device="cpu")
    voice=torch.load(assets/"af_heart.pt",map_location="cpu",weights_only=True)
    started=time.monotonic()
    with torch.inference_mode():
        chunks=list(pipe(segment["text"],voice=voice,speed=1.0,split_pattern=None))
    elapsed=time.monotonic()-started
    if len(chunks)!=1:raise ValueError("MULTICHUNK_NOT_QUALIFIED")
    result=chunks[0]
    audio=result.audio.detach().cpu().numpy()
    if audio.ndim!=1 or not np.isfinite(audio).all() or not 0<len(audio)<=RATE*40:raise ValueError("AUDIO_BOUNDS")
    if np.max(np.abs(audio))>=1:raise ValueError("MODEL_CLIPPED")
    pcm=np.rint(audio*32767).astype("<i2")
    out.mkdir()
    native=out/"native.wav";target=out/"narration.wav"
    with wave.open(str(native),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(RATE);f.writeframes(pcm.tobytes())
    subprocess.run([str(ffmpeg),"-hide_banner","-loglevel","error","-nostdin","-threads","2","-i",str(native),
        "-af","aresample=48000:resampler=swr:dither_method=none","-ac","1","-c:a","pcm_s16le","-n",str(target)],check=True,timeout=30)
    n=wav_info(native,RATE);q=wav_info(target,TARGET)
    if q["sample_count"]!=2*n["sample_count"]:raise ValueError("RESAMPLE_COUNT_MISMATCH")
    tokens=[{"text":t.text,"start_ts":getattr(t,"start_ts",None),"end_ts":getattr(t,"end_ts",None)} for t in (result.tokens or [])]
    intervals,unknown=predicted_intervals(words,segment["word_ids"],tokens,n["sample_count"])
    manifest={**segment,"text_sha256":hashlib.sha256(segment["text"].encode()).hexdigest(),"model_id":"hexgrad/Kokoro-82M:v1.0","voice_id":"af_heart","model_sha256":MODEL_SHA,"voice_sha256":VOICE_SHA,"config_sha256":sha(config),
        "library_versions":{k:md.version(k) for k in ("kokoro","torch","misaki","numpy","transformers","spacy","en-core-web-sm")},"seed":SEED,"speed":1.0,
        "device":"cpu","original":n,"resampled":q,"resampled_wav_path":"narration.wav","word_intervals":intervals,"unknown_word_ids":unknown,"raw_model_tokens":tokens,
        "inference_seconds":round(elapsed,6),"real_time_factor":elapsed/n["duration_seconds"],"timing_method":"predicted_not_independently_aligned","commercial_release":"BLOCKED","human_listening":"NOT_RUN"}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print("N04_TTS="+json.dumps(manifest,sort_keys=True))
    return manifest

def main():
    p=argparse.ArgumentParser()
    p.add_argument("segment",type=Path);p.add_argument("assets",type=Path);p.add_argument("out",type=Path)
    p.add_argument("--ffmpeg",type=Path,required=True)
    a=p.parse_args()
    if not a.ffmpeg.is_absolute() or not a.ffmpeg.is_file():raise ValueError("TRUSTED_FFMPEG_REQUIRED")
    synthesize(json.loads(a.segment.read_bytes()),a.assets,a.out,a.ffmpeg)
if __name__=="__main__":main()
