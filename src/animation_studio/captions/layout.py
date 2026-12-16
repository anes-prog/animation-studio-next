"""Bounded English caption layout from verified speech intervals, not transcription."""
import re
from functools import lru_cache
from pathlib import Path
from ..timeline.align import Speech,need
from ..timeline.compile import nearest,ceil_frame
from ..runtime.manifest import digest

SAFE=(90,1330,900,1530)
FONT_SIZE=54
MAX_WIDTH=760
WEAK=set("a an the of to in on at by for with and or but that its".split())
TOKEN=re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?(?:-[A-Za-z]+(?:'[A-Za-z]+)?)*[,.!?;-]*")

class FontMeasure:
    def __init__(self,path):
        from PIL import ImageFont
        path=Path(path)
        need(path.is_file() and not path.is_symlink() and path.stat().st_size<2_000_000,"CAPTION_FONT")
        self.sha256=digest(path.read_bytes())
        self.font=ImageFont.truetype(str(path),FONT_SIZE)
        need(self.font.getname()[0]=="DejaVu Sans","CAPTION_FONT_FAMILY")
    def width(self,text):
        a,b,c,d=self.font.getbbox(text,stroke_width=3)
        return max(c-a,self.font.getlength(text)+6)

def tokens(text):
    result=TOKEN.findall(text)
    need(" ".join(result)==" ".join(text.split()),"CAPTION_UNSUPPORTED_PUNCTUATION")
    return result

def wrap(words,measure):
    full=" ".join(words)
    if measure(full)<=MAX_WIDTH:return [full]
    options=[]
    for k in range(2,len(words)-1):
        a,b=" ".join(words[:k])," ".join(words[k:])
        wa,wb=measure(a),measure(b)
        if max(wa,wb)<=MAX_WIDTH:
            penalty=abs(wa-wb)+(220 if words[k-1].lower().rstrip(",.!?;-") in WEAK else 0)
            options.append((penalty,k,[a,b]))
    return min(options)[2] if options else None

def layout(speech,measure):
    need(isinstance(speech,Speech),"CAPTION_SPEECH")
    words=tokens(speech.text); intervals=speech.intervals
    need(len(words)==len(intervals)==len(speech.word_ids) and len(words)<=100 and len(set(speech.word_ids))==len(words),"CAPTION_WORDS")
    prev=0
    for wid,w in zip(speech.word_ids,intervals):
        need(w.word_id==wid and type(w.start_sample) is int and type(w.end_sample) is int and prev<=w.start_sample<w.end_sample<=speech.sample_count,"CAPTION_TIMING")
        prev=w.end_sample
    n=len(words)
    # No artificial shortening. A cue can extend up to 200 ms into a following pause.
    def candidate(i,j):
        part=words[i:j]; lines=wrap(part,measure)
        if not lines:return None
        start=nearest(intervals[i].start_sample)
        end=nearest(min(speech.sample_count,intervals[j-1].end_sample+9600,
                         intervals[j].start_sample if j<n else speech.sample_count))
        if j==n:end=min(end,ceil_frame(speech.sample_count))
        if end<=start:return None
        duration=(end-start)/30; chars=len(" ".join(part))
        if duration>4.5:return None
        cps=chars/duration
        warnings=[]
        if cps>20:warnings.append("CPS_HIGH")
        if duration<0.8:warnings.append("SHORT_CUE")
        if len(part)==1 and n>1:warnings.append("SINGLE_WORD_CUE")
        # Strong punctuation preferred. Don't split immediately after weak words.
        score=4+80*len(warnings)+max(0,cps-20)*3
        if j<n:
            score+=0 if part[-1][-1] in ".!?" else 2 if part[-1][-1] in ",;" else 9
            if part[-1].lower().rstrip(",.!?;-") in WEAK:score+=24
        if len(lines)==2:
            score+=1
            # A weak-word line ending must affect cue segmentation as well as wrapping.
            # This lets a natural shorter cue beat a balanced but awkward two-line cue.
            if lines[0].split()[-1].lower().rstrip(",.!?;-") in WEAK:score+=32
        return score,{"word_ids":list(speech.word_ids[i:j]),"lines":lines,"start_sample":intervals[i].start_sample,
          "end_sample":intervals[j-1].end_sample,"start_frame":start,"end_frame":end,
          "max_width_px":round(max(measure(x) for x in lines),3),"chars_per_second":round(cps,3),"warnings":warnings}
    @lru_cache(None)
    def solve(i):
        if i==n:return 0,[]
        best=None
        for j in range(i+1,min(n,i+20)+1):
            c=candidate(i,j)
            if not c:continue
            rest=solve(j)
            if rest is None:continue
            score=c[0]+rest[0]
            if best is None or score<best[0]:best=score,[c[1]]+rest[1]
        return best
    answer=solve(0)
    need(answer is not None,"CAPTION_UNFIT")
    cues=answer[1]
    need([w for c in cues for w in c["word_ids"]]==list(speech.word_ids),"CAPTION_COVERAGE")
    need(" ".join(x for c in cues for x in c["lines"])==" ".join(words),"CAPTION_TEXT")
    need(all(a["end_frame"]<=b["start_frame"] for a,b in zip(cues,cues[1:])),"CAPTION_OVERLAP")
    return {"audio_sha256":speech.audio_sha256,"text_sha256":digest(speech.text.encode()),"timing_source_sha256":speech.timing_source_sha256,
            "timing_methods":sorted(set(w.method for w in intervals)),"frame_count":ceil_frame(speech.sample_count),
            "safe_area":list(SAFE),"font_size":FONT_SIZE,"cues":cues,"warnings":[{"cue":i+1,"codes":c["warnings"]} for i,c in enumerate(cues) if c["warnings"]]}


def phrase_cues(text,word_ids,measure,start_frame,speech_end_frame,end_frame):
    """Bounded sub-cues using actual phrase boundaries; estimated internal timing.

    No word alignment is invented. Prefer existing single cue, otherwise
    partition by measured width, punctuation and reading load. Allocate internal
    boundaries proportionally to character weights over the spoken interval.
    Authored pause belongs only to the final cue.
    """
    words=tokens(text);n=len(words)
    need(1<=n<=20 and len(word_ids)==n and len(set(word_ids))==n,"PHRASE_CAPTION_WORDS")
    need(all(type(v) is int for v in (start_frame,speech_end_frame,end_frame))
         and 0<=start_frame<speech_end_frame<=end_frame,"PHRASE_CAPTION_TIMING")
    weights=[len(w)+1 for w in words];prefix=[0]
    for w in weights:prefix.append(prefix[-1]+w)
    boundaries=[start_frame+((speech_end_frame-start_frame)*w+prefix[-1]//2)//prefix[-1] for w in prefix]
    def candidate(i,j):
        lines=wrap(words[i:j],measure)
        if lines is None:return None
        a,b=boundaries[i],end_frame if j==n else boundaries[j]
        if b<=a:return None
        duration=(b-a)/30;cps=len(" ".join(words[i:j]))/duration
        if cps>22 or duration>4.5:return None
        score=10+max(0,cps-20)*3+(100 if duration<.8 else 0)
        if j<n:
            last=words[j-1]
            score+=0 if last[-1] in ".!?" else 2 if last[-1] in ",;" else 9
            if last.lower().rstrip(",.!?;-") in WEAK:score+=24
        if len(lines)==2 and lines[0].split()[-1].lower().rstrip(",.!?;-") in WEAK:score+=12
        if j-i==1 and n>1:score+=50
        return score,{"word_ids":list(word_ids[i:j]),"lines":lines,"start_frame":a,"end_frame":b,
            "max_width_px":round(max(measure(x) for x in lines),3),"chars_per_second":round(cps,3),
            "timing_method":"phrase_boundary" if i==0 and j==n else "estimated_character_weight_within_phrase",
            "warnings":(["SHORT_CUE"] if duration<.8 else [])+(["CPS_HIGH"] if cps>20 else [])}
    whole=candidate(0,n)
    if whole:result=[whole[1]]
    else:
        @lru_cache(None)
        def solve(i):
            if i==n:return 0,[]
            best=None
            for j in range(i+1,n+1):
                c=candidate(i,j)
                if c is None:continue
                rest=solve(j)
                if rest is None:continue
                score=c[0]+rest[0]
                if best is None or score<best[0]:best=score,[c[1]]+rest[1]
            return best
        answer=solve(0)
        need(answer is not None,"PHRASE_CAPTION_UNFIT")
        result=answer[1]
    need([w for c in result for w in c["word_ids"]]==list(word_ids),"CAPTION_COVERAGE")
    need(" ".join(x for c in result for x in c["lines"])==" ".join(words),"CAPTION_TEXT")
    need(result[0]["start_frame"]==start_frame and result[-1]["end_frame"]==end_frame and
         all(a["end_frame"]==b["start_frame"] for a,b in zip(result,result[1:])),"CAPTION_CONTIGUITY")
    return result

def timestamp(frame,ass=False):
    # floor quantization preserves the first intended frame at 30 CFR.
    units=frame*(100 if ass else 1000)//30
    scale=100 if ass else 1000
    h,rem=divmod(units,3600*scale);m,rem=divmod(rem,60*scale);s,f=divmod(rem,scale)
    return f"{h}:{m:02}:{s:02}.{f:02}" if ass else f"{h:02}:{m:02}:{s:02},{f:03}"

def export_srt(result):
    return "\n\n".join(f"{i}\n{timestamp(c['start_frame'])} --> {timestamp(c['end_frame'])}\n"+"\n".join(c["lines"]) for i,c in enumerate(result["cues"],1))+"\n"

def export_ass(result):
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,DejaVu Sans,54,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,3,0,5,90,180,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    return header+"".join("Dialogue: 0,"+timestamp(c["start_frame"],True)+","+timestamp(c["end_frame"],True)+",Caption,,0,0,0,,"+r"{\an5\pos(495,1430)\q2}"+r"\N".join(c["lines"])+"\n" for c in result["cues"])
