"""Native before/after independent text repair with unchanged scientific motion."""
import json, sys, shutil, hashlib
from copy import deepcopy
from pathlib import Path
from animation_studio.engines.manim_ce.supervisor import execute
from animation_studio.engines.manim_ce.fonts import FONT_PATH
from animation_studio.runtime.store import RunStore
from animation_studio.runtime.manifest import encode, digest
from animation_studio.runtime.dag import editorial_repair_plan
from animation_studio.quality.relayout import propose_text_layout
from animation_studio.quality.inspect import decode_samples, contact_sheet, measure, Expectation
from animation_studio.quality.composition import analyze_samples

def main(root,revision,fixture,lock):
    root.mkdir(mode=0o700)
    work=root/"workers";work.mkdir()
    evidence=root/"evidence";evidence.mkdir()
    data=json.loads(fixture.read_bytes())
    data.update(job_id="relayout_before",budget_id="pilot_math_2d_v1",renderer_commit=revision)
    scene=data["scenes"][0]
    scene["objects"][1]["style"]={"fill":"#F4C44E","stroke":"#F4C44E","stroke_width":2}
    scene["objects"].append({"id":"heading","type":"text","position":[0,-3.5],"font_id":"dejavu_sans","align":"center","size_px":28,"text":"Circular motion","style":{"fill":"#FFFFFF"}})
    scene["required_capabilities"].append("text")
    # Existing trusted distribution font; worker rechecks identity and family.
    font=FONT_PATH.read_bytes()
    data["asset_manifest"]=[{"asset_id":"dejavu_sans","relative_path":"fonts/dejavu.ttf","media_type":"font/ttf","byte_count":len(font),"sha256":hashlib.sha256(font).hexdigest(),"provenance":"Ubuntu fonts-dejavu-core system font","license_id":"Bitstream Vera and DejaVu font license","license_ref":"fonts-dejavu-core copyright","license_revision":"distribution package","creator":"DejaVu font project","kind":"font","allowed_use":"development","review_status":"approved","approval_evidence_id":"dev_font_review"}]
    original=deepcopy(scene)
    ix=[0,56,112,168,224,280,336,392,449]
    def render(job,label):
        report=execute(encode(job),work,lock,revision,resolution="final")
        with RunStore(work,job["job_id"]) as store:
            video=store.output_path("render_scene","video")
            assert digest(video.read_bytes())==report["sha256"]
            frames=decode_samples(video,width=1080,height=1920,count=450,indices=ix)
            shutil.copyfile(video,evidence/(label+".mp4"))
        (evidence/(label+".ppm")).write_bytes(contact_sheet(frames,ix))
        (evidence/(label+".json")).write_bytes(encode({"worker":report,"composition":analyze_samples(frames)}))
        (evidence/(label+"-job.json")).write_bytes(encode(job))
        return report,frames
    before,frames=render(data,"before")
    proposal=propose_text_layout(scene,before["layout"],["heading"])
    (evidence/"proposal.json").write_bytes(encode(proposal))
    assert proposal["status"]=="CANDIDATE",proposal
    data["scenes"][0]=proposal["candidate_scene"];data["job_id"]="relayout_after"
    corrected=data["scenes"][0]
    assert [o for o in original["objects"] if o["id"]!="heading"]==[o for o in corrected["objects"] if o["id"]!="heading"]
    assert {k:v for k,v in original.items() if k!="objects"}=={k:v for k,v in corrected.items() if k!="objects"}
    plan=editorial_repair_plan([{**proposal,"scene_id":scene["scene_id"]},{"scene_id":"unrelated","status":"NO_PROPOSAL"}])
    assert plan["affected_scenes"]==[scene["scene_id"]] and plan["unchanged_scenes"]==["unrelated"]
    after,corrected_frames=render(data,"after")
    warnings=lambda r:sorted({w["code"] for sample in r["layout"]["samples"] for w in sample["warnings"] if "heading" in w["objects"]})
    assert "TEXT_IN_CAPTION_BAND" in warnings(before)
    assert not warnings(after),warnings(after)
    oracle=Expectation("planet",(244,196,78),(0,0,270,480),0,450,"translate",1,10000)
    import math
    shifts=[]
    for i in ix:
        a=measure(frames[i],oracle);b=measure(corrected_frames[i],oracle)
        assert a["pixels"]>0 and b["pixels"]>0
        shifts.append(math.dist(a["centroid"],b["centroid"]))
    assert max(shifts)<1.5
    result={"scope":"native_synthetic_text_relayout","before_warnings":warnings(before),"after_warnings":warnings(after),"max_motion_marker_shift_px":max(shifts),"frames_each":450,"changes":proposal["changes"],"repair_plan":plan,"human_playback":"NOT_RUN","production_approved":False}
    (evidence/"comparison.json").write_bytes(encode(result))
    print(json.dumps(result,sort_keys=True))
if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]),Path(sys.argv[4]))
