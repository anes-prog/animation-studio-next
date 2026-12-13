"""N08.01 bounded local synthetic batch; explicit resume, no external calls."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid

from .integration import read_bundle
from .manifest import NodeSpec, digest, encode
from .store import RunStore, atomic_write
from .locks import plain
from ..contracts.semantic import resource
from ..engines.manim_ce.supervisor import execute, scratch_bytes
from ..media.ffmpeg import assemble, Segment
from ..media.probe import require
from ..media.verify import sha256_file
from ..quality.inspect import decode_samples, inspect_samples

MAX_ARTIFACT = 64 * 1024**2
LOCK_SHA = "768014becc4a9db7261d2192ada9687f1c8c192c183ac6955e733f92a1d3afc6"


def owned_dir(p):
    p=Path(p)
    plain(p,directory=True)
    if os.name=="posix":
        s=p.stat()
        require(s.st_uid==os.getuid() and s.st_mode & 0o077==0,"PRIVATE_BATCH_ROOT")
    return p


def plan(jobs, wav, pad, bundle_hash, revision):
    specs=[]
    for raw,j,oracle,indices in jobs:
        identity=digest(encode({"job":j.sha256,"raw":digest(raw),"oracle":asdict(oracle),
                               "indices":indices,"renderer":revision,"lock":LOCK_SHA,"resolution":"final"}))
        specs.append(NodeSpec("render-"+j.scene_ids[0],identity))
    final=digest(encode({"bundle":bundle_hash,"order":[s.id for s in specs],
                         "audio":sha256_file(wav),"pad":pad,"renderer":revision,"lock":LOCK_SHA}))
    return (*specs,NodeSpec("assemble",final,tuple(s.id for s in specs)))


def budget_check(root):
    policy=resource("budgets.example.json")
    require(policy["status"]=="APPROVED_DEVELOPMENT_BUDGET","BUDGET_UNAPPROVED")
    require(shutil.disk_usage(root).free>=policy["preflight"]["min_free_scratch_bytes"],"SCRATCH_PREFLIGHT")
    require(scratch_bytes(root)<.8*policy["budget"]["max_scratch_bytes"],"BATCH_SCRATCH_GUARD")


def bounded_video(p):
    p=Path(p);plain(p)
    require(0<p.stat().st_size<=MAX_ARTIFACT,"BATCH_ARTIFACT_LIMIT")
    return p.read_bytes()


def render_scene(raw,j,oracle,indices,attempt,lock,revision):
    worker=execute(raw,attempt,lock,revision,resolution="final")
    with RunStore(attempt,j.job_id) as ws:
        require(ws.verify()["succeeded"]==1,"RENDER_CHECKPOINT")
        p=ws.output_path("render_scene","video")
        require(sha256_file(p)==worker["sha256"],"RENDER_HASH")
        frames=decode_samples(p,width=1080,height=1920,count=j.total_frames,indices=indices)
        quality=inspect_samples(j.scene_ids[0],frames,[oracle],j.total_frames)
        require(quality["status"]=="NO_SAMPLED_ISSUES","SCENE_QUALITY_ISSUES")
        return {"video":bounded_video(p),"report":encode({"worker":worker,"quality":quality})}


def prepare_store(store,specs,*,resume,retry_interrupted):
    previous=store.snapshot()["nodes"]
    if previous:
        require(resume,"EXPLICIT_RESUME_REQUIRED")
        expected={s.id:(s.input_sha256,sorted(s.dependencies)) for s in specs}
        actual={n:(v["input_sha256"],v["dependencies"]) for n,v in previous.items()}
        require(actual==expected,"BATCH_IDENTITY_CHANGED")
        if any(v["state"]=="running" for v in previous.values()):
            # Abrupt host death may leave encoder process groups outside the parent.
            # Caller must independently stop orphan workers before explicit recovery.
            require(retry_interrupted,"INTERRUPTED_WORK_REQUIRES_RECONCILIATION")
            store.recover()
    return store.reconcile(specs)


def export_verified(store,root):
    path=store.output_path("assemble","video")
    raw=store.output_path("assemble","report").read_bytes()
    report=json.loads(raw)
    require(sha256_file(path)==report["media"]["sha256"],"FINAL_HASH_MISMATCH")
    out=root/"evidence"
    if not out.exists():out.mkdir(mode=0o700)
    owned_dir(out)
    dest=out/"integrated.mp4"
    if dest.exists() or dest.is_symlink():
        plain(dest);require(sha256_file(dest)==report["media"]["sha256"],"EXISTING_OUTPUT_CONFLICT")
    else:
        # Output is a separate file; editing it cannot alter checkpoint objects.
        fd,tmp=tempfile.mkstemp(dir=out,prefix=".export-")
        try:
            with os.fdopen(fd,"wb") as f:
                with path.open("rb") as src:shutil.copyfileobj(src,f,1024*1024)
                f.flush();os.fsync(f.fileno())
            os.link(tmp,dest)
        finally:
            Path(tmp).unlink(missing_ok=True)
    target=out/"report.json"
    if target.exists() or target.is_symlink():
        plain(target);require(target.read_bytes()==raw,"EXISTING_REPORT_CONFLICT")
    else:atomic_write(target,raw)
    return report


def run_batch(bundle,root,lock,revision,*,resume=False,retry_interrupted=False,max_new_scenes=None):
    require(type(resume) is bool and type(retry_interrupted) is bool and
            (not retry_interrupted or resume),"RESUME_FLAGS")
    require(max_new_scenes is None or type(max_new_scenes) is int and 1<=max_new_scenes<=5,"PAUSE_LIMIT")
    lock=Path(lock)
    require(sha256_file(lock)==LOCK_SHA,"PROFILE_LOCK_MISMATCH")
    jobs,wav,pad,bundle_hash=read_bundle(bundle,revision)
    specs=plan(jobs,wav,pad,bundle_hash,revision)
    root=Path(root).absolute()
    if not root.exists():
        require(not resume and not root.is_symlink(),"BATCH_NOT_FOUND")
        root.mkdir(mode=0o700)
    owned_dir(root)
    budget_check(root)
    attempts=root/"attempts"
    if not attempts.exists():attempts.mkdir(mode=0o700)
    owned_dir(attempts)
    with RunStore(root,"batch",create=not resume) as store:
        rec=prepare_store(store,specs,resume=resume,retry_interrupted=retry_interrupted)
        new=0;reused=[]
        for spec,(raw,j,oracle,indices) in zip(specs,jobs):
            state=store.snapshot()["nodes"][spec.id]["state"]
            if state=="succeeded":
                reused.append(spec.id);continue
            if max_new_scenes is not None and new>=max_new_scenes:
                return {"status":"paused","completed":store.verify()["succeeded"],"reused":reused,
                        "new_scenes":new,"production_approved":False}
            budget_check(root)
            store.start(spec.id,retry_local=retry_interrupted)
            try:
                attempt=attempts/uuid.uuid4().hex;attempt.mkdir(mode=0o700)
                outputs=render_scene(raw,j,oracle,indices,attempt,lock,revision)
                store.commit(spec.id,outputs);new+=1
            except BaseException as exc:
                store.finish_failure(spec.id,canceled=isinstance(exc,KeyboardInterrupt));raise
        state=store.snapshot()["nodes"]["assemble"]["state"]
        if state!="succeeded":
            budget_check(root)
            store.start("assemble",retry_local=retry_interrupted)
            try:
                # Re-read all input hashes, including audio, before final encode.
                fresh=read_bundle(bundle,revision)
                require(fresh[3]==bundle_hash and plan(*fresh,revision)==specs,"INPUT_CHANGED")
                segments=[Segment(store.output_path(s.id,"video"),j.total_frames) for s,(_,j,_,_) in zip(specs,jobs)]
                with tempfile.TemporaryDirectory(dir=attempts,prefix="assembly-") as tmp:
                    final=Path(tmp)/"video.mp4"
                    media=assemble(segments,wav,final,width=1080,height=1920,final_pad_samples=pad)
                    report={"scope":"synthetic_batch_only","bundle_sha256":bundle_hash,
                            "renderer_commit":revision,"media":media,
                            "scene_reports":[json.loads(store.output_path(s.id,"report").read_bytes()) for s in specs[:-1]],
                            "production_approved":False,"publication_allowed":False,"human_playback":"NOT_RUN"}
                    store.commit("assemble",{"video":bounded_video(final),"report":encode(report)})
            except BaseException as exc:
                store.finish_failure("assemble",canceled=isinstance(exc,KeyboardInterrupt));raise
        report=export_verified(store,root)
        return {"status":"verified_fixture","new_scenes":new,"reused":reused,"media":report["media"],
                "production_approved":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle",type=Path);p.add_argument("--work-dir",type=Path,required=True)
    p.add_argument("--lock-file",type=Path,required=True);p.add_argument("--renderer-commit",required=True)
    p.add_argument("--development-probe",action="store_true",required=True)
    p.add_argument("--resume",action="store_true");p.add_argument("--retry-interrupted-after-reconciliation",action="store_true")
    p.add_argument("--max-new-scenes",type=int)
    a=p.parse_args()
    try:
        print(json.dumps(run_batch(a.bundle,a.work_dir,a.lock_file,a.renderer_commit,resume=a.resume,
                    retry_interrupted=a.retry_interrupted_after_reconciliation,max_new_scenes=a.max_new_scenes),sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status":"error","kind":type(exc).__name__}))
        return 1


if __name__=="__main__":raise SystemExit(main())
