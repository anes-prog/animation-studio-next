"""Bounded public synthetic CPU voice qualification. Setup network only; inference isolated."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from animation_studio.engines.preflight import linux_capacity
from animation_studio.engines.manim_ce.supervisor import process_rss
from animation_studio.runtime.cache import bytes_used
from animation_studio.runtime.profiles import sha

GIB=1024**3
ROOT=Path(__file__).resolve().parents[1]

def checked(argv,env,root,deadline,storage_cap,rss_cap=None):
    start=time.monotonic()
    log=root/"phase.log"
    with log.open("wb") as f:
        p=subprocess.Popen([str(x) for x in argv],cwd=root,env=env,stdin=subprocess.DEVNULL,
                           stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
        peak_rss=peak_bytes=0
        try:
            while True:
                peak_bytes=max(peak_bytes,bytes_used(root))
                peak_rss=max(peak_rss,process_rss(p.pid))
                if time.monotonic()>=deadline:raise RuntimeError("WALL_BUDGET")
                if peak_bytes>=storage_cap:raise RuntimeError(f"STORAGE_BUDGET measured={peak_bytes} cap={storage_cap}")
                if rss_cap and peak_rss>=int(rss_cap*.9):raise RuntimeError("RSS_GUARD")
                if p.poll() is not None:break
                time.sleep(.2)
        finally:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            p.wait(timeout=5)
            f.flush()
        with log.open("rb") as f:
            f.seek(max(0,log.stat().st_size-65536))
            print(f.read().decode(errors="replace"),flush=True)
        if p.returncode:raise RuntimeError("COMMAND_FAILED_"+Path(argv[0]).name)
    return {"wall_seconds":round(time.monotonic()-start,3),"sampled_peak_tree_rss_bytes":peak_rss,"sampled_peak_owned_storage_bytes":peak_bytes,"final_owned_bytes":bytes_used(root)}

def main():
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("evidence",type=Path);p.add_argument("--uv",type=Path,required=True)
    p.add_argument("--segment",type=Path,default=ROOT/"examples/pilots/narration.json")
    a=p.parse_args()
    cpu,mem=linux_capacity()
    if cpu is None or mem is None or cpu<2 or mem<3*GIB or shutil.disk_usage(a.root.parent).free<8*GIB:raise RuntimeError("PREFLIGHT_BUDGET")
    a.root.mkdir();a.evidence.mkdir()
    project=a.root/"profile";project.mkdir()
    assets=a.root/"assets";assets.mkdir()
    home=a.root/"home";home.mkdir()
    temp=a.root/"tmp";temp.mkdir()
    cache=a.root/"cache";cache.mkdir()
    shutil.copyfile(ROOT/"profiles/voice/pyproject.toml",project/"pyproject.toml")
    manifest=json.loads((ROOT/"profiles/voice/assets.json").read_bytes())
    env={"PATH":"/usr/bin:/bin","HOME":str(home),"TMPDIR":str(temp),"LANG":"C.UTF-8","UV_CACHE_DIR":str(cache),
         "UV_NO_PROGRESS":"1","UV_NO_MANAGED_PYTHON":"1","UV_LINK_MODE":"copy","UV_PROJECT_ENVIRONMENT":str(a.root/"venv"),
         "OPENBLAS_NUM_THREADS":"2","OMP_NUM_THREADS":"2","MKL_NUM_THREADS":"2","CUDA_VISIBLE_DEVICES":""}
    deadline=time.monotonic()+480
    metrics={}
    lock=project/"uv.lock"
    expected_lock="73a66fedc718ac33328ab6d5d435d03a26d38958c7c79f09f27cf81f16cb41ce"
    trusted_lock=ROOT/"profiles/voice/uv.lock"
    if not trusted_lock.is_file() or sha(trusted_lock)!=expected_lock:
        raise RuntimeError("VOICE_LOCK_MISSING_OR_MISMATCH")
    shutil.copyfile(trusted_lock,lock)
    lock_mode="committed"
    shutil.copyfile(lock,a.evidence/"uv.lock")
    print("VOICE_LOCK_BEGIN",flush=True)
    print(lock.read_text(),end="",flush=True)
    print("VOICE_LOCK_END",flush=True)
    metrics["sync"]=checked([a.uv,"sync","--locked","--no-dev","--no-cache","--project",project,"--python",sys.executable],env,a.root,deadline,2*GIB)
    if sha(lock)!=expected_lock:raise RuntimeError("VOICE_LOCK_CHANGED_DURING_SYNC")
    py=a.root/"venv/bin/python"
    metrics["pip_check"]=checked([a.uv,"pip","check","--python",py],env,a.root,deadline,2*GIB)
    for name,m in manifest["files"].items():
        url=m["url"]
        metrics[name]=checked(["/usr/bin/curl","--fail","--location","--silent","--show-error","--max-time","120","--max-filesize",str(m["max_bytes"]),"-o",assets/name,url],env,a.root,deadline,2*GIB)
        path=assets/name
        if not 0<path.stat().st_size<=m["max_bytes"] or (m["sha256"] and sha(path)!=m["sha256"]):raise RuntimeError("PINNED_ASSET_MISMATCH")
        m.update(actual_sha256=sha(path),actual_bytes=path.stat().st_size)
    setup={"lock_mode":lock_mode,"lock_sha256":sha(lock),"assets":manifest,"metrics":metrics,"owned_bytes":bytes_used(a.root),"wall_budget_seconds":480,
           "preflight":{"cpu":cpu,"available_memory_bytes":mem},"production_approved":False}
    (a.evidence/"setup.json").write_text(json.dumps(setup,indent=2))
    print("N04_SETUP="+json.dumps(setup,sort_keys=True),flush=True)
    # Actual inference, no network: namespace required. Drop to original unprivileged UID/GID.
    prefix=["sudo","unshare","--net","--setgid",str(os.getgid()),"--setuid",str(os.getuid())]
    if subprocess.run(prefix+["true"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode!=0:
        raise RuntimeError("NETWORK_NAMESPACE_UNAVAILABLE")
    env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",TORCH_FORCE_WEIGHTS_ONLY_LOAD="1",UV_OFFLINE="1")
    cpus=sorted(os.sched_getaffinity(0))[:2]
    out=a.root/"audio"
    # sudo may reset env; pass an explicit allowlisted environment to env -i inside namespace.
    argv=prefix+["env","-i",*[k+"="+v for k,v in env.items()],"taskset","-c",",".join(map(str,cpus)),py,"-I",ROOT/"src/animation_studio/audio/tts.py",
        a.segment.resolve(),assets,out,"--ffmpeg","/usr/bin/ffmpeg"]
    inference=checked(argv,env,a.root,time.monotonic()+180,3*GIB,2*GIB)
    result=json.loads((out/"manifest.json").read_bytes())
    if result["original"]["sample_count"]*2!=result["resampled"]["sample_count"]:raise RuntimeError("SAMPLE_COUNT")
    for name in ("native.wav","narration.wav"):
        subprocess.run(["/usr/bin/ffmpeg","-v","error","-xerror","-i",str(out/name),"-f","null","-"],check=True,timeout=30)
    shutil.copytree(out,a.evidence/"audio")
    report={"setup":setup,"inference":inference,"audio":result,"network":"CI_NETNS_DROPPED_UID","full_decode":"PASS",
            "scope":"synthetic_development_only","human_listening":"NOT_RUN","production_approved":False}
    (a.evidence/"report.json").write_text(json.dumps(report,indent=2))
    print("N04_REPORT="+json.dumps(report,sort_keys=True),flush=True)
    for f in sorted(a.evidence.rglob("*")):
        if f.is_file():print(sha(f)+"  "+f.relative_to(a.evidence).as_posix())
if __name__=="__main__":main()
