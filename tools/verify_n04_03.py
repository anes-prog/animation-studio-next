"""Actual accepted WAV + exact N04.02 lexical map; render caption-only proof."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from animation_studio.timeline.align import predicted_from_map
from animation_studio.timeline.compile import compile_timeline
from animation_studio.captions.layout import FontMeasure,layout,export_srt,export_ass
from animation_studio.runtime.manifest import digest,encode
ROOT=Path(__file__).resolve().parents[1]
FF="/usr/bin/ffmpeg"
FP="/usr/bin/ffprobe"
FONT=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
def run(args,cwd):
    subprocess.run(args,cwd=cwd,check=True,timeout=120,stdin=subprocess.DEVNULL)
def main():
    p=argparse.ArgumentParser();p.add_argument("artifact",type=Path);p.add_argument("out",type=Path);p.add_argument("revision");a=p.parse_args()
    begin=time.monotonic()
    wav=a.artifact/"audio/narration.wav";manifest=a.artifact/"audio/manifest.json"
    assert digest(wav.read_bytes())=="0b2c2e5e97c2c70ee0926485df90274e435231f3b27090d2835bc17d8389238b"
    assert digest(manifest.read_bytes())=="4b42d11dc1ab7c7535b443d773c685708821bfeb8ef746f040c4803510be9ac0"
    mapping=json.loads((ROOT/"examples/pilots/timeline/lexical-map.json").read_bytes())
    speech=predicted_from_map(wav,json.loads(manifest.read_bytes()),mapping)
    measure=FontMeasure(FONT)
    assert Path(subprocess.check_output(["/usr/bin/fc-match","-f","%{file}","DejaVu Sans"],text=True).strip()).resolve()==FONT.resolve()
    r=layout(speech,measure.width);n=r["frame_count"];assert n==372
    a.out.mkdir();out=a.out.resolve()
    (out/"captions.srt").write_text(export_srt(r),encoding="utf-8")
    (out/"captions.ass").write_text(export_ass(r),encoding="utf-8")
    (out/"captions.json").write_text(json.dumps(r,indent=2)+"\n")
    # Full-resolution ASS coordinates, 540x960 proof; only caption pixels on plain background.
    # Encode 372 exact frames; AAC pad is explicit and audio count is verified below.
    run([FF,"-v","error","-nostdin","-threads","2","-filter_threads","2","-f","lavfi","-i","color=c=0x101820:s=540x960:r=30",
         "-i",str(wav.resolve()),"-vf","ass=captions.ass","-af","apad=pad_len=1152","-frames:v",str(n),
         "-c:v","libx264","-threads","2","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-ac","1","-movflags","+faststart","preview.mp4"],out)
    v=json.loads(subprocess.check_output([FP,"-v","error","-show_streams","-of","json",str(out/"preview.mp4")]))
    vs=next(s for s in v["streams"] if s["codec_type"]=="video");au=next(s for s in v["streams"] if s["codec_type"]=="audio")
    assert (vs["width"],vs["height"],vs["nb_frames"],vs["avg_frame_rate"],vs["codec_name"],vs["pix_fmt"],vs["sample_aspect_ratio"])==(540,960,str(n),"30/1","h264","yuv420p","1:1")
    assert au["sample_rate"]=="48000" and au["channels"]==1 and abs(float(au["duration"])-12.4)<=0.022
    run([FF,"-v","error","-xerror","-i","preview.mp4","-f","null","-"],out)
    # Exhaustive decoded luma bounds, including every active and inactive frame.
    # White text threshold 170 detects glyph interiors; safe-area margin covers stroke.
    from PIL import Image
    proc=subprocess.Popen([FF,"-v","error","-threads","2","-i","preview.mp4","-map","0:v:0","-pix_fmt","gray","-f","rawvideo","-"],cwd=out,stdout=subprocess.PIPE)
    bounds=[];active=0
    try:
        for i in range(n):
            raw=proc.stdout.read(540*960);assert len(raw)==540*960
            im=Image.frombytes("L",(540,960),raw);bb=im.point([0]*170+[255]*86).getbbox()
            expected=any(c["start_frame"]<=i<c["end_frame"] for c in r["cues"])
            assert bool(bb)==expected,(i,bb,expected)
            if bb:
                active+=1;x0,y0,x1,y1=bb
                assert 48<=x0<x1<=447 and 668<=y0<y1<=762,(i,bb)
                bounds.append(bb)
        assert proc.stdout.read(1)==b"" and proc.wait(timeout=5)==0
    finally:
        if proc.poll() is None:proc.kill();proc.wait()
    pts=json.loads(subprocess.check_output([FP,"-v","error","-select_streams","v:0","-show_frames","-show_entries","frame=best_effort_timestamp","-of","json",str(out/"preview.mp4")]))["frames"]
    from fractions import Fraction
    assert len(pts)==n and all(Fraction(int(x["best_effort_timestamp"]))*Fraction(vs["time_base"])==Fraction(i,30) for i,x in enumerate(pts))
    report={"source_commit":a.revision,"scope":"caption-only proof, not narrated animation pilot","audio_sha256":speech.audio_sha256,
            "font":{"path":str(FONT),"sha256":measure.sha256,"family":"DejaVu Sans","rights":"development only; prior font review"},
            "word_count":len(speech.word_ids),"cue_count":len(r["cues"]),"warnings":r["warnings"],"cues":r["cues"],
            "frames":n,"active_caption_frames":active,"decoded_glyph_bounds_540":[min(b[0] for b in bounds),min(b[1] for b in bounds),max(b[2] for b in bounds),max(b[3] for b in bounds)],
            "exact_pts":"PASS","full_decode":"PASS","caption_presence_all_frames":"PASS","human_phone_playback":"NOT_RUN","timing":"predicted",
            "preview_sha256":digest((out/"preview.mp4").read_bytes()),"wall_seconds":round(time.monotonic()-begin,3),"production_approved":False}
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print("N04_CAPTIONS="+json.dumps(report,sort_keys=True),flush=True)
    for f in sorted(out.iterdir()):print(digest(f.read_bytes())+"  "+f.name)
if __name__=="__main__":main()
