"""Native, bounded before/after framing experiment on the existing orbit fixture."""
import json
import sys
from copy import deepcopy
from pathlib import Path
import shutil
from animation_studio.engines.manim_ce.supervisor import execute
from animation_studio.runtime.store import RunStore
from animation_studio.quality.inspect import decode_samples,contact_sheet,measure,Expectation
from animation_studio.quality.composition import analyze_samples
from animation_studio.quality.framing import propose_framing
from animation_studio.media.verify import sha256_file
from animation_studio.runtime.manifest import encode

def main(root,revision,fixture,lock):
    root.mkdir(mode=0o700)
    work=root/"workers";work.mkdir()
    evidence=root/"evidence";evidence.mkdir()
    data=json.loads(fixture.read_bytes())
    data.update(job_id="framing_before",budget_id="pilot_math_2d_v1",renderer_commit=revision)
    # Distinct marker color for independent motion checks; same in both renders.
    data["scenes"][0]["objects"][1]["style"]={"fill":"#F4C44E","stroke":"#F4C44E","stroke_width":2}
    original=deepcopy(data)
    indices=[0,56,112,168,224,280,336,392,449]
    def render(job,label):
        raw=encode(job)
        report=execute(raw,work,lock,revision,resolution="final")
        with RunStore(work,job["job_id"]) as store:
            path=store.output_path("render_scene","video")
            assert sha256_file(path)==report["sha256"]
            frames=decode_samples(path,width=1080,height=1920,count=450,indices=indices)
            shutil.copyfile(path,evidence/(label+".mp4"))
        (evidence/(label+".ppm")).write_bytes(contact_sheet(frames,indices))
        comp=analyze_samples(frames)
        (evidence/(label+".json")).write_bytes(encode({"worker":report,"composition":comp}))
        (evidence/(label+"-job.json")).write_bytes(raw)
        return frames,comp
    before,baseline=render(data,"before")
    proposal=propose_framing(data["scenes"][0],baseline)
    (evidence/"proposal.json").write_bytes(encode(proposal))
    assert proposal["status"]=="CANDIDATE",proposal
    data["job_id"]="framing_after"
    data["scenes"][0]=proposal["candidate_scene"]
    assert original["scenes"][0]=={**data["scenes"][0],"camera":original["scenes"][0]["camera"]}
    after,corrected=render(data,"after")
    # Same orbit, timing, object identity; verify observed marker motion under new camera.
    oracle=Expectation("planet",(244,196,78),(0,0,270,480),0,450,"translate",1,10000)
    a=[measure(before[i],oracle) for i in indices]
    c=[measure(after[i],oracle) for i in indices]
    assert all(x["pixels"]>0 for x in a+c)
    import math
    def excursion(seq):
        return max(math.dist(x["centroid"],y["centroid"]) for x in seq for y in seq)
    ratio=excursion(c)/excursion(a)
    assert abs(ratio-proposal["scale_factor"])<.08
    def mean(report,key):
        return sum(x[key] for x in report["observations"])/len(indices)
    result={"scope":"native_fixed_camera_synthetic_comparison","frames_each":450,
        "before_occupancy":mean(baseline,"foreground_fraction"),"after_occupancy":mean(corrected,"foreground_fraction"),
        "before_warnings":baseline["warnings"],"after_warnings":corrected["warnings"],
        "marker_excursion_ratio":ratio,"scale_factor":proposal["scale_factor"],
        "geometry_and_timing_unchanged":True,"human_playback":"NOT_RUN","production_approved":False}
    assert result["after_occupancy"]>result["before_occupancy"]
    assert not any(x["caption_band_pixels"]>=30 or x["outside_horizontal_safe_pixels"]>=30 for x in corrected["observations"])
    (evidence/"comparison.json").write_bytes(encode(result))
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]))
