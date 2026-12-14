"""Explicit synthetic Linux development probe; no provider or production execution."""
import argparse
from importlib.resources import files
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time

from ...contracts.semantic import validate,resource,ValidationError,budget_for,EXTENDED_BUDGET_ID
from ..registry import MATH_2D,MATH_2D_EXTENDED
from ..preflight import inspect
from ..selector import select
from ...runtime.store import RunStore
from ...runtime.manifest import NodeSpec,digest,node_input_digest
from ...runtime.locks import StoreError
from ...runtime.portability import native_profile,clean_env
from .compiler import check_scene
from .fonts import verify_font

LOG_LIMIT=65536

def process_rss(pgid):
    total=0
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            fields=(path/"stat").read_text().rsplit(")",1)[1].split()
            if int(fields[2])==pgid:
                total+=max(0,int(fields[21]))*os.sysconf("SC_PAGE_SIZE")
        except (FileNotFoundError,ProcessLookupError):
            continue
    return total

def scratch_bytes(root):
    total=0
    for parent,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            p=Path(parent)/name
            try:
                s=p.lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISLNK(s.st_mode):
                raise StoreError(7,"WORKER_SYMLINK")
            if stat.S_ISREG(s.st_mode):
                total+=s.st_size
    return total

def run_worker(directory,ffmpeg,ffprobe,budget,timeout=None,*,resolution='preview'):
    """One process group, sanitized environment, sampled tree RSS/scratch, bounded logs."""
    from .worker import dimensions
    dimensions(resolution)
    directory=Path(directory).absolute()
    home=directory/"home"
    home.mkdir(mode=0o700)
    env={**clean_env(home,directory,media=True),
         "OPENBLAS_NUM_THREADS":"2","OMP_NUM_THREADS":"2","MKL_NUM_THREADS":"2",
         "NUMEXPR_NUM_THREADS":"2","PYTHONNOUSERSITE":"1"}
    argv=[sys.executable,"-I","-m","animation_studio.engines.manim_ce.worker",ffmpeg,ffprobe,resolution]
    start=time.monotonic()
    deadline=start+min(budget["max_wall_seconds"],timeout if timeout is not None else budget["max_wall_seconds"])
    job=None
    if os.name=="nt":
        from ...runtime.windows_job import WindowsJob
        job=WindowsJob(argv,cwd=directory,env=env,memory_bytes=budget["max_rss_bytes"],threads=budget["max_threads"])
        proc=job.proc
    else:
        proc=subprocess.Popen(argv,cwd=directory,env=env,stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
    log=bytearray()
    def drain():
        for chunk in iter(lambda:proc.stdout.read(4096),b""):
            log.extend(chunk[:max(0,LOG_LIMIT-len(log))])
    thread=threading.Thread(target=drain,daemon=True)
    thread.start()
    peak_rss=peak_scratch=0
    reason=None
    try:
        while True:
            peak_rss=max(peak_rss,(job.rss() if job is not None else process_rss(proc.pid)))
            peak_scratch=max(peak_scratch,scratch_bytes(directory.parent))
            if peak_rss>=int(budget["max_rss_bytes"]*.9):
                reason="RSS_GUARD";break
            if peak_scratch>=int(budget["max_scratch_bytes"]*.9):
                reason="SCRATCH_GUARD";break
            if time.monotonic()>=deadline:
                reason="WALL_TIMEOUT";break
            if proc.poll() is not None:
                break
            time.sleep(.2)
    finally:
        # Kill remaining members, including encoder/decoder children, on any exit.
        if job is not None:
            job.close()
        else:
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass
        proc.wait(timeout=5)
        thread.join(timeout=5)
        proc.stdout.close()
    if reason:
        raise StoreError(5,reason)
    if proc.returncode!=0:
        raise StoreError(6,"WORKER_FAILED")
    return {"wall_seconds":round(time.monotonic()-start,3),"sampled_peak_tree_rss_bytes":peak_rss,
            "sampled_peak_scratch_bytes":peak_scratch,"sample_interval_seconds":.2,
            "captured_log_bytes":len(log),"log_limit_bytes":LOG_LIMIT}

def execute(raw,root,lock,revision,*,resolution='preview'):
    from .worker import dimensions
    width,height=dimensions(resolution)
    checked=validate(raw)
    job=checked.job
    data=job.as_dict()
    if data["renderer_commit"]!=revision:
        raise ValidationError(2,"RENDERER_REVISION_MISMATCH","/renderer_commit")
    if len(data["scenes"])!=1 or data["project_id"]!="synthetic":
        raise ValidationError(3,"SINGLE_SYNTHETIC_SCENE_ONLY","/scenes")
    profile=native_profile(MATH_2D_EXTENDED if checked.budget_id==EXTENDED_BUDGET_ID else MATH_2D)
    if os.name=="nt" and data["asset_manifest"]:
        raise ValidationError(3,"WINDOWS_FONT_ASSETS_NOT_QUALIFIED","/asset_manifest")
    inventory=inspect(profile,lock_file=lock,scratch_dir=root)
    select(raw,{profile.id:inventory},development_probe=True,profiles=(profile,))
    check_scene(data["scenes"][0])
    verify_font(data)
    policy=resource("budgets.example.json")
    budget=budget_for(checked.budget_id)
    ffmpeg,ffprobe=(shutil.which(x) for x in ("ffmpeg","ffprobe"))
    if not ffmpeg or not ffprobe:
        raise StoreError(4,"MEDIA_EXECUTABLE_MISSING")
    ffmpeg,ffprobe=(str(Path(x).resolve()) for x in (ffmpeg,ffprobe))
    # Store only verified outputs. This is a new synthetic run, not auto-resume.
    with RunStore(root,job.job_id,create=True) as store:
        fingerprint=node_input_digest(normalized_input_sha256=job.sha256,
            schema_sha256=digest(files("animation_studio").joinpath("_protocol/schemas/protocol-v1.schema.json").read_bytes()),
            engine_commit=revision,profile_lock_sha256=MATH_2D.lock_sha256,
            settings_sha256=digest(json.dumps({"budget":budget,"resolution":resolution},sort_keys=True).encode()),seed=data["seed"])
        store.reconcile((NodeSpec("render_scene",fingerprint),))
        store.start("render_scene")
        try:
            stage=store.directory/"worker"
            stage.mkdir(mode=0o700)
            (stage/"job.json").write_bytes(job.canonical_bytes)
            metrics=run_worker(stage,ffmpeg,ffprobe,budget,resolution=resolution)
            result=json.loads((stage/"worker.json").read_bytes())
            video=stage/"segment.mp4"
            # A small development preview only: bound the in-memory commit.
            if video.stat().st_size>64*1024**2:
                raise StoreError(5,"PREVIEW_OUTPUT_TOO_LARGE")
            from ...runtime.locks import plain
            plain(video)
            plain(stage/"worker.json")
            blob=video.read_bytes()
            if (result["job_sha256"]!=job.sha256 or result["scene_id"]!=job.scene_ids[0]
                or (result["width"],result["height"])!=(width,height)
                or result["frame_count"]!=job.total_frames or result["sha256"]!=digest(blob)
                or result["bytes"]!=len(blob) or result["decode"]!="PASS" or result["pts"]!="PASS"):
                raise StoreError(7,"WORKER_RESULT_MISMATCH")
            layout=stage/"layout.json"
            plain(layout)
            if layout.stat().st_size>2_000_000:raise StoreError(5,"LAYOUT_REPORT_BUDGET")
            result["layout"]=json.loads(layout.read_bytes())
            result.update(metrics=metrics,scope="synthetic_development_"+resolution,production_approved=False,
                          renderer_commit=revision,profile_lock_sha256=MATH_2D.lock_sha256)
            store.commit("render_scene",{"video":blob,"report":json.dumps(result,sort_keys=True).encode()})
            store.verify()
            return result
        except BaseException as exc:
            store.finish_failure("render_scene",canceled=isinstance(exc,KeyboardInterrupt))
            raise

def main():
    p=argparse.ArgumentParser(description="Explicit synthetic Manim preview, not production")
    p.add_argument("job",type=Path)
    p.add_argument("--work-dir",type=Path,required=True)
    p.add_argument("--lock-file",type=Path,required=True)
    p.add_argument("--renderer-commit",required=True)
    p.add_argument("--development-probe",action="store_true",required=True)
    p.add_argument("--resolution",choices=("preview","final"),default="preview")
    args=p.parse_args()
    try:
        with args.job.open("rb") as stream:
            raw=stream.read(2_000_001)
        print(json.dumps(execute(raw,args.work_dir,args.lock_file,args.renderer_commit,resolution=args.resolution),sort_keys=True))
        return 0
    except ValidationError as exc:
        print(json.dumps({"status":"error","code":exc.code,"reason":exc.reason}))
        return exc.code
    except StoreError as exc:
        print(json.dumps({"status":"error","code":exc.code,"reason":exc.reason}))
        return exc.code
    except KeyboardInterrupt:
        return 9
    except Exception:
        print('{"status":"error","code":10,"reason":"INTERNAL_ERROR"}')
        return 10

if __name__=="__main__":
    raise SystemExit(main())
