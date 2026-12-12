"""Verify exact accepted N04.01 WAV and compile a real timing-only synthetic scene."""
import argparse
from pathlib import Path
import json
import sys
from dataclasses import asdict
from animation_studio.timeline.align import predicted_from_map
from animation_studio.timeline.compile import compile_timeline
from animation_studio.runtime.manifest import digest,encode

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=argparse.ArgumentParser();p.add_argument("artifact",type=Path);p.add_argument("out",type=Path);p.add_argument("revision")
    a=p.parse_args()
    mpath=a.artifact/"audio/manifest.json";wav=a.artifact/"audio/narration.wav"
    assert digest(mpath.read_bytes())=="4b42d11dc1ab7c7535b443d773c685708821bfeb8ef746f040c4803510be9ac0"
    assert digest(wav.read_bytes())=="0b2c2e5e97c2c70ee0926485df90274e435231f3b27090d2835bc17d8389238b"
    m=json.loads(mpath.read_bytes())
    mapping=json.loads((ROOT/"examples/pilots/timeline/lexical-map.json").read_bytes())
    fixture=json.loads((ROOT/"examples/pilots/timeline/anchors.json").read_bytes())
    speech=predicted_from_map(wav,m,mapping)
    timeline=compile_timeline([{**fixture,"speech":speech}])
    assert len(speech.intervals)==32 and all(x.method=="predicted" for x in speech.intervals)
    assert timeline["sample_count"]==594048 and timeline["duration_frames"]==372 and timeline["final_silence_samples"]==1152
    assert speech.intervals[9].word_id=="w010" and speech.intervals[12].word_id=="w013" and speech.intervals[9].start_sample<speech.intervals[12].start_sample
    assert all(x["start_frame"]<x["end_frame"] for x in timeline["scenes"][0]["local"]["events"])
    a.out.mkdir()
    report={"source_commit":a.revision,"accepted_artifact_id":16621937967,"audio_sha256":speech.audio_sha256,
            "manifest_sha256":digest(mpath.read_bytes()),"lexical_map_sha256":digest(encode(mapping)),
            "word_count":len(speech.intervals),"unknown_word_ids":[],"timing_method":"predicted","independent_acoustic_alignment":"NOT_RUN",
            "sample_count":speech.sample_count,"frame_count":timeline["duration_frames"],"final_silence_samples":timeline["final_silence_samples"],
            "events":timeline["scenes"][0]["local"]["events"],"timeline_sha256":digest(encode(timeline)),
            "scope":"real accepted audio timing proof only; below 450-frame video pilot minimum; no render",
            "production_approved":False}
    for name,data in (("timeline.json",timeline),("report.json",report)):
        (a.out/name).write_bytes(json.dumps(data,indent=2,ensure_ascii=True).encode()+b"\n")
    print("N04_TIMELINE="+json.dumps(report,sort_keys=True))
    for path in sorted(a.out.iterdir()):print(digest(path.read_bytes())+"  "+path.name)
if __name__=="__main__":main()
