"""N06.03: bounded synthetic multi-scene integration, not private production admission."""
import argparse
from importlib.resources import files
import json
from pathlib import Path
import re
import shutil

from ..contracts.semantic import validate, resource
from ..engines.manim_ce.compiler import check_scene
from ..engines.manim_ce.supervisor import execute
from ..engines.manim_ce.fonts import verify_font
from ..media.ffmpeg import Segment, assemble, validate_wav
from ..media.probe import local_file, require
from ..media.verify import sha256_file
from ..quality.inspect import Expectation, sample_indices, decode_samples, inspect_samples, contact_sheet
from ..runtime.manifest import decode, digest, encode, identifier, is_sha
from ..runtime.store import RunStore

MAX_SCENES = 5
MAX_JOB_BYTES = 2_000_000
LEAF = re.compile(r"[a-z0-9_-]{1,64}\.(json|wav)")


def bounded(path):
    p=local_file(path)
    require(p.stat().st_size <= MAX_JOB_BYTES,"DOCUMENT_BUDGET")
    return p.read_bytes()


def resolve(root, name, checksum):
    require(isinstance(name,str) and LEAF.fullmatch(name) and is_sha(checksum),"BUNDLE_FILE")
    path=local_file(root/name)
    require(path.parent == root and sha256_file(path)==checksum,"BUNDLE_HASH_OR_PATH")
    return path


def read_bundle(bundle, revision):
    p=local_file(bundle);root=p.parent
    d=decode(bounded(p))
    require(isinstance(d,dict) and set(d)=={"schema_version","scope","renderer_commit","scenes","audio","final_pad_samples"},
            "BUNDLE_FIELDS")
    require(type(d["schema_version"]) is int and d["schema_version"]==1
            and d["scope"]=="synthetic_development" and d["renderer_commit"]==revision
            and isinstance(revision,str) and re.fullmatch(r"[a-f0-9]{40}",revision),"BUNDLE_IDENTITY")
    require(isinstance(d["scenes"],list) and 1<=len(d["scenes"])<=MAX_SCENES,"SCENE_BUDGET")
    jobs=[];seen=set();scene_ids=set()
    for entry in d["scenes"]:
        require(isinstance(entry,dict) and set(entry)=={"file","sha256","oracle"},"SCENE_ENTRY")
        path=resolve(root,entry["file"],entry["sha256"])
        raw=bounded(path)
        checked=validate(raw).job
        data=checked.as_dict()
        require(data["mode"]=="fixture" and data["project_id"]=="synthetic"
                and data["renderer_commit"]==revision and data["audio_mode"]=="silent"
                and len(data["scenes"])==1 and data["budget_id"]=="pilot_math_2d_v1","SYNTHETIC_SINGLE_SCENE_ONLY")
        s=data["scenes"][0]
        require(checked.job_id not in seen and s["scene_id"] not in scene_ids,"DUPLICATE_SCENE_OR_JOB")
        seen.add(checked.job_id);scene_ids.add(s["scene_id"])
        require(450<=checked.total_frames<=600,"SCENE_FRAME_BUDGET")
        check_scene(s);verify_font(data)
        o=entry["oracle"]
        require(isinstance(o,dict) and set(o)=={"object_id","color","safe_box","start_frame","end_frame","kind","min_pixels","max_pixels","min_excursion"},
                "ORACLE_FIELDS")
        oracle=Expectation(object_id=o["object_id"],color=tuple(o["color"]),safe_box=tuple(o["safe_box"]),
                           start_frame=o["start_frame"],end_frame=o["end_frame"],kind=o["kind"],
                           min_pixels=o["min_pixels"],max_pixels=o["max_pixels"],min_excursion=o["min_excursion"])
        require(any(m["object_id"]==oracle.object_id and m["start_frame"]==oracle.start_frame
                    and m["end_frame"]==oracle.end_frame for m in s["expected_motion"]),"ORACLE_NOT_BOUND")
        require(oracle.kind=="translate","FIXTURE_MOTION_ORACLE_REQUIRED")
        indices=sample_indices([oracle],checked.total_frames)
        jobs.append((raw,checked,oracle,indices))
    count=sum(j.total_frames for _,j,_,_ in jobs)
    require(1800<=count<=2400,"INTEGRATION_FRAME_BUDGET")
    audio=d["audio"]
    require(isinstance(audio,dict) and set(audio)=={"file","sha256","kind"}
            and audio["kind"]=="synthetic_test_tones","SYNTHETIC_AUDIO_REQUIRED")
    wav=resolve(root,audio["file"],audio["sha256"])
    pad=d["final_pad_samples"]
    require(type(pad) is int and 0<=pad<1600,"PAD_BUDGET")
    validate_wav(wav,count*1600,pad)
    return jobs,wav,pad,digest(bounded(p))


def integrate(bundle,root,lock,revision):
    """One qualified synthetic worker at a time; final evidence only after verification."""
    jobs,wav,pad,bundle_hash=read_bundle(bundle,revision)
    root=Path(root).absolute()
    require(root.parent.is_dir() and not root.exists() and not root.is_symlink(),"NEW_OWNED_RUN_REQUIRED")
    budget=resource("budgets.example.json")
    require(shutil.disk_usage(root.parent).free>=budget["preflight"]["min_free_scratch_bytes"],"SCRATCH_PREFLIGHT")
    root.mkdir(mode=0o700)
    work=root/"workers";work.mkdir(mode=0o700)
    out=root/"evidence";out.mkdir(mode=0o700)
    paths=[];reports=[];quality=[]
    source_audio_hash=sha256_file(wav)
    for i,(raw,j,oracle,indices) in enumerate(jobs):
        result=execute(raw,work,lock,revision,resolution="final")
        with RunStore(work,j.job_id) as store:
            require(store.verify()["succeeded"]==1,"RENDER_CHECKPOINT")
            path=store.output_path("render_scene","video")
            require(sha256_file(path)==result["sha256"],"SEGMENT_HASH")
            frames=decode_samples(path,width=1080,height=1920,count=j.total_frames,indices=indices)
            q=inspect_samples(j.scene_ids[0],frames,[oracle],j.total_frames)
            (out/f"scene_{i:02d}.ppm").write_bytes(contact_sheet(frames,indices))
            (out/f"scene_{i:02d}.json").write_bytes(encode(q))
            quality.append(q)
            require(q["status"]=="NO_SAMPLED_ISSUES","SCENE_QUALITY_ISSUES")
            paths.append(Segment(path,j.total_frames))
            reports.append(result)
    require(source_audio_hash==sha256_file(wav),"AUDIO_CHANGED")
    final=assemble(paths,wav,out/"integrated.mp4",width=1080,height=1920,final_pad_samples=pad)
    schema_hash=digest(files("animation_studio").joinpath("_protocol/schemas/protocol-v1.schema.json").read_bytes())
    report={"schema_version":1,"scope":"synthetic_development_only","bundle_sha256":bundle_hash,
            "renderer_commit":revision,"protocol_sha256":schema_hash,"audio_kind":"synthetic_test_tones",
            "audio_sha256":source_audio_hash,"scenes":reports,"quality":quality,"media":final,
            "human_playback":"NOT_RUN","speech_alignment":"NOT_APPLICABLE_TEST_TONES",
            "production_approved":False,"publication_allowed":False}
    (out/"report.json").write_bytes(encode(report))
    print(json.dumps({"frames":final["frame_count"],"sha256":final["sha256"],"audio_lufs":final["audio_lufs"],
                      "scenes":len(reports),"scope":report["scope"]},sort_keys=True),flush=True)
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path)
    p.add_argument("--work-dir",required=True,type=Path)
    p.add_argument("--lock-file",required=True,type=Path)
    p.add_argument("--renderer-commit",required=True)
    p.add_argument("--development-probe",action="store_true",required=True)
    a=p.parse_args()
    try:
        integrate(a.bundle,a.work_dir,a.lock_file,a.renderer_commit)
        return 0
    except Exception as exc:
        # Only stable error class, never job strings or external secrets.
        print(json.dumps({"status":"error","kind":type(exc).__name__}))
        return 1


if __name__=="__main__":
    raise SystemExit(main())
