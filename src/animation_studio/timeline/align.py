"""Hash-bound speech timing; predictions are never acoustic alignment."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import math
from pathlib import Path
import wave

from ..audio.tts import validate_segment
from ..runtime.manifest import digest,encode,is_sha

RATE=48000
MAX_SAMPLES=RATE*40
PUNCT=set(",.!?;-")

def need(ok,reason):
    if not ok: raise ValueError(reason)

def sample_at(seconds):
    need(type(seconds) in (int,float) and math.isfinite(seconds) and 0<=seconds<=40,"INVALID_SECONDS")
    return int((Decimal(str(seconds))*RATE).to_integral_value(rounding=ROUND_HALF_UP))

@dataclass(frozen=True,slots=True)
class WordInterval:
    word_id:str
    start_sample:int
    end_sample:int
    method:str
    confidence:float|None

@dataclass(frozen=True,slots=True)
class Speech:
    segment_id:str
    text:str
    word_ids:tuple[str,...]
    audio_sha256:str
    sample_count:int
    intervals:tuple[WordInterval,...]
    timing_source_sha256:str

def verified_audio(path,manifest):
    path=Path(path)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size<=MAX_SAMPLES*2+65536,"WAV_PATH_OR_SIZE")
    raw=path.read_bytes()
    actual=digest(raw)
    meta=manifest["resampled"]
    need(meta["sha256"]==actual,"AUDIO_HASH_MISMATCH")
    import io
    with wave.open(io.BytesIO(raw),"rb") as f:
        need((f.getframerate(),f.getnchannels(),f.getsampwidth(),f.getcomptype())==(RATE,1,2,"NONE"),"WAV_FORMAT")
        n=f.getnframes()
        need(0<n<=MAX_SAMPLES and type(meta["sample_count"]) is int and meta["sample_count"]==n and meta["sample_rate"]==RATE,"WAV_COUNT")
        need(len(f.readframes(n+1))==2*n,"WAV_TRUNCATED")
    return actual,n

def segment_fields(manifest):
    s={k:manifest[k] for k in ("segment_id","text","word_ids")}
    words=validate_segment(s)
    need(digest(s["text"].encode())==manifest["text_sha256"],"TEXT_HASH_MISMATCH")
    return s,words

def group_phonemes(raw,n):
    """Only explicit space/punctuation delimiters; preserve all time boundaries."""
    need(isinstance(raw,list) and 0<len(raw)<=4000,"PHONEME_COUNT")
    groups=[];group=[];previous=0
    for t in raw:
        need(isinstance(t,dict) and set(t)=={"phoneme","start_seconds","end_seconds"},"PHONEME_KEYS")
        p=t["phoneme"]
        need(isinstance(p,str) and 0<len(p)<=8,"PHONEME_VALUE")
        start,end=sample_at(t["start_seconds"]),sample_at(t["end_seconds"])
        need(previous<=start<=end<=n,"PHONEME_BOUNDS")
        previous=end
        if p.isspace() or p in PUNCT:
            if group:groups.append(group);group=[]
        else:
            group.append((p,start,end))
    if group:groups.append(group)
    return [("".join(x[0] for x in g),g[0][1],g[-1][2]) for g in groups]

def predicted_from_map(wav,manifest,lexical_map):
    """Trusted, explicit contextual lexical mapping, not a count-only heuristic.
    The mapping must be independently reviewed for lexical correspondence.
    No word-time estimates from character counts or guessed boundaries.
    """
    s,words=segment_fields(manifest)
    actual,n=verified_audio(wav,manifest)
    need(set(lexical_map)=={"audio_sha256","text_sha256","phoneme_sha256","words"},"MAP_KEYS")
    raw=manifest["raw_model_phonemes"]
    need(lexical_map["audio_sha256"]==actual and lexical_map["text_sha256"]==manifest["text_sha256"] and lexical_map["phoneme_sha256"]==digest(encode(raw)),"MAP_IDENTITY")
    groups=group_phonemes(raw,n)
    entries=lexical_map["words"]
    need(isinstance(entries,list) and len(entries)==len(groups)==len(words),"UNRESOLVED_WORD_GROUPS")
    intervals=[]
    for word,wid,item,(phonemes,start,end) in zip(words,s["word_ids"],entries,groups):
        need(item=={"word_id":wid,"word":word,"phonemes":phonemes},"LEXICAL_MAP_MISMATCH")
        need(start<end,"EMPTY_WORD_INTERVAL")
        intervals.append({"word_id":wid,"start_sample":start,"end_sample":end,"method":"predicted","confidence":None})
    timing={"audio_sha256":actual,"text_sha256":manifest["text_sha256"],"word_intervals":intervals,
            "source_kind":"model_phonemes_with_explicit_lexical_map","source_sha256":digest(encode(lexical_map))}
    return validated_speech(wav,manifest,timing)

def validated_speech(wav,manifest,timing):
    """Validate externally supplied timing records; 'aligned/reviewed' are provenance labels,
    not proof that an alignment algorithm or human review actually ran."""
    s,_=segment_fields(manifest)
    actual,n=verified_audio(wav,manifest)
    need(set(timing)=={"audio_sha256","text_sha256","word_intervals","source_kind","source_sha256"},"TIMING_KEYS")
    need(timing["audio_sha256"]==actual and timing["text_sha256"]==manifest["text_sha256"] and is_sha(timing["source_sha256"]),"TIMING_IDENTITY")
    kind=timing["source_kind"]
    methods={"model_phonemes_with_explicit_lexical_map":"predicted","independent_alignment":"aligned","human_audio_review":"reviewed"}
    need(kind in methods,"TIMING_SOURCE")
    entries=timing["word_intervals"]
    need(isinstance(entries,list) and len(entries)==len(s["word_ids"]),"UNRESOLVED_WORDS")
    out=[];previous=0
    for wid,x in zip(s["word_ids"],entries):
        need(isinstance(x,dict) and set(x)=={"word_id","start_sample","end_sample","method","confidence"},"INTERVAL_KEYS")
        need(x["word_id"]==wid and x["method"]==methods[kind],"WORD_ID_OR_METHOD")
        a,b=x["start_sample"],x["end_sample"]
        need(type(a) is int and type(b) is int and previous<=a<b<=n,"WORD_INTERVAL_BOUNDS")
        c=x["confidence"]
        need(c is None or (type(c) in (float,int) and math.isfinite(c) and 0<=c<=1),"CONFIDENCE")
        need(x["method"]!="predicted" or c is None,"PREDICTED_CONFIDENCE_UNSUPPORTED")
        out.append(WordInterval(wid,a,b,x["method"],c));previous=b
    return Speech(s["segment_id"],s["text"],tuple(s["word_ids"]),actual,n,tuple(out),digest(encode(timing)))
