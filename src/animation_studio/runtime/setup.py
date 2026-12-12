"""Explicit setup only: locked native dependencies, pinned core, reusable owned environment."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import threading

from .profiles import profile_for,read_profile,system_inventory,sha,CORE,UV_VERSION,WHEEL_NAME
from .cache import owned_root,owned_dir,bytes_used,clear_owned_cache
from .locks import StoreError,JobLock,require,plain
from .manifest import digest,encode
from .store import atomic_write
from .portability import clean_env,python_path
from ..contracts.semantic import resource

PROBE="""import json,importlib.metadata as m
import manim,numpy,cairo,manimpango,jsonschema
from animation_studio.engines.registry import MATH_2D
print(json.dumps({d.metadata['Name'].lower().replace('_','-'):d.version for d in m.distributions()},sort_keys=True))
"""

def windows_sync_flags(allowed):
    """srt 3.5.3 is source-only in the reviewed lock; native wheels remain mandatory."""
    require(allowed.get("srt")=="3.5.3","WINDOWS_SRT_PIN_MISMATCH",4)
    return [arg for name in sorted(allowed) if name!="srt" for arg in ("--no-build-package",name)]

def command(argv,env,root,deadline,cap):
    require(time.monotonic()<deadline,"SETUP_TIMEOUT",5)
    job=None
    if os.name=="nt":
        from .windows_job import WindowsJob
        job=WindowsJob(argv,cwd=root,env=env,memory_bytes=2*1024**3,threads=2)
        p=job.proc
    else:
        p=subprocess.Popen(argv,env=env,cwd=root,stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
    data=bytearray()
    def drain():
        for chunk in iter(lambda:p.stdout.read(4096),b""):
            data.extend(chunk[:max(0,65536-len(data))])
    t=threading.Thread(target=drain,daemon=True);t.start()
    try:
        while p.poll() is None:
            require(time.monotonic()<deadline,"SETUP_TIMEOUT",5)
            require(bytes_used(root)<cap,"SETUP_STORAGE_GUARD",5)
            time.sleep(.2)
    finally:
        if job is not None:
            job.close()
        else:
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        p.wait(timeout=5);t.join(timeout=5);p.stdout.close()
    if p.returncode!=0:
        # Local owned diagnostic only; never echo arbitrary native output in the CLI.
        # Public synthetic CI can read the bounded log explicitly.
        stage="NATIVE_IMPORT_PROBE"
        if Path(argv[0]).stem.lower()=="uv":
            stage={"--version":"UV_VERSION","sync":"UV_SYNC"}.get(argv[1],"UV_OTHER")
            if argv[1]=="pip": stage="UV_PIP_"+str(argv[2]).upper()
        atomic_write(root/"setup-failure.log",bytes(data))
        raise StoreError(4,"SETUP_COMMAND_FAILED_"+stage+"_EXIT_"+str(p.returncode))
    require(bytes_used(root)<=cap,"SETUP_STORAGE_LIMIT",5)
    return data.decode("utf-8",errors="replace").strip()

def inspect_environment(python,allowed,env,root,deadline,cap,uv):
    raw=command([str(python),"-I","-c",PROBE],env,root,deadline,cap)
    try:
        packages=json.loads(raw.splitlines()[-1])
    except (ValueError,IndexError) as exc:
        raise StoreError(4,"ENVIRONMENT_PROBE_INVALID") from exc
    require(isinstance(packages,dict) and all(allowed.get(n)==v for n,v in packages.items()),"INSTALLED_PACKAGE_NOT_LOCKED_OR_PINNED",4)
    require(all(packages.get(n)==v for n,v in {**CORE,"animation-studio-next":"0.1.0",
        "manim":"0.22.1","numpy":"2.4.2","manimpango":"0.7.1","pycairo":"1.29.2"}.items()),"REQUIRED_PACKAGE_MISMATCH",4)
    command([str(uv),"pip","check","--python",str(python)],env,root,deadline,cap)
    return packages

def setup(*,profile_id,profile_dir,root_path,uv_path,wheel_path,offline=False,slot="primary"):
    started=time.monotonic()
    policy=resource("budgets.example.json")["preflight"]
    deadline=started+policy["max_setup_seconds"]
    cap=policy["max_installed_plus_cache_bytes"]
    require(slot in ("primary","offline-test"),"UNKNOWN_ENVIRONMENT_SLOT",2)
    require(slot!="offline-test" or offline,"OFFLINE_TEST_REQUIRES_OFFLINE",2)
    profile=profile_for(profile_id)
    profile_dir=Path(profile_dir).absolute()
    allowed=read_profile(profile_dir,profile)
    uv=Path(uv_path).absolute();wheel=Path(wheel_path).absolute()
    plain(uv);plain(wheel)
    require(wheel.name==WHEEL_NAME,"UNTRUSTED_WHEEL_NAME",4)
    # Check system dependencies and reserve disk before mutating owned root.
    parent=Path(root_path).absolute().parent
    inventory=system_inventory(profile,parent)
    root=owned_root(root_path)
    with JobLock(root/"setup.lock"):
        cache=owned_dir(root,"cache");home=owned_dir(root,"home");temp=owned_dir(root,"tmp")
        env={**clean_env(home,temp,media=True),
             "UV_CACHE_DIR":str(cache),"UV_NO_PROGRESS":"1","UV_NO_CONFIG":"1",
             "UV_NO_MANAGED_PYTHON":"1","UV_LINK_MODE":"copy","UV_OFFLINE":"1" if offline else "0",
             "UV_DEFAULT_INDEX":"https://pypi.org/simple","OPENBLAS_NUM_THREADS":"2","OMP_NUM_THREADS":"2"}
        require(command([str(uv),"--version"],env,root,deadline,cap).split()[:2]==["uv",UV_VERSION],"UV_VERSION_MISMATCH",4)
        identity={"profile":profile.id,"lock_sha256":profile.lock_sha256,"wheel_sha256":sha(wheel),
                  "uv_sha256":sha(uv),"uv_version":UV_VERSION,"system":inventory,"core_pins":CORE}
        fingerprint=digest(encode(identity))
        envdir=root/("env-"+slot)
        receipt=envdir/"setup-receipt.json"
        python=python_path(envdir)
        if envdir.exists() or envdir.is_symlink():
            plain(envdir,directory=True)
            require(receipt.is_file(),"INCOMPLETE_ENVIRONMENT_USE_NEW_OWNED_ROOT",8)
            plain(receipt)
            old=json.loads(receipt.read_bytes())
            require(old.get("fingerprint")==fingerprint,"ENVIRONMENT_IDENTITY_CHANGED_USE_NEW_ROOT",8)
            packages=inspect_environment(python,allowed,env,root,deadline,cap,uv)
            require(packages==old.get("packages"),"ENVIRONMENT_PACKAGE_DRIFT",4)
            status="reused"
            install_commands=0
        else:
            envdir=owned_dir(root,"env-"+slot)
            project=owned_dir(envdir,"project")
            for name in ("pyproject.toml","uv.lock"):
                atomic_write(project/name,(profile_dir/name).read_bytes())
            read_profile(project,profile)
            env["UV_PROJECT_ENVIRONMENT"]=str(envdir/"venv")
            flag=["--offline"] if offline else []
            sync_flag=flag+windows_sync_flags(allowed) if os.name=="nt" else flag
            wheel_flag=flag+["--no-build"] if os.name=="nt" else flag
            command([str(uv),"sync","--locked","--no-dev","--no-managed-python","--python",sys.executable,
                     "--project",str(project),*sync_flag],env,root,deadline,cap)
            # Install exact core runtime pins and trusted local wheel, no resolver-selected transitives.
            command([str(uv),"pip","install","--no-deps","--python",str(python),*wheel_flag,
                     *[n+"=="+v for n,v in sorted(CORE.items())],str(wheel)],env,root,deadline,cap)
            read_profile(project,profile)
            packages=inspect_environment(python,allowed,env,root,deadline,cap,uv)
            atomic_write(receipt,encode({"fingerprint":fingerprint,"identity":identity,"packages":packages}))
            status="installed"
            install_commands=2
        return {"status":status,"profile":profile.id,"slot":slot,"offline":offline,
                "fingerprint":fingerprint,"python":str(python),"packages":packages,
                "install_commands":install_commands,"owned_total_bytes":bytes_used(root),
                "cache_bytes":bytes_used(cache),"environment_bytes":bytes_used(envdir),
                "wall_seconds":round(time.monotonic()-started,3),"system":inventory,
                "production_approved":False,"core_distribution_hashes_pinned":False}

def main():
    p=argparse.ArgumentParser(description="Explicit development environment setup; never called by render")
    p.add_argument("--profile",default="math-2d")
    p.add_argument("--profile-dir",type=Path)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--uv",type=Path)
    p.add_argument("--wheel",type=Path)
    p.add_argument("--offline",action="store_true")
    p.add_argument("--slot",choices=("primary","offline-test"),default="primary")
    p.add_argument("--clear-cache",action="store_true")
    args=p.parse_args()
    try:
        if args.clear_cache:
            result=clear_owned_cache(args.root)
        else:
            require(all(x is not None for x in (args.profile_dir,args.uv,args.wheel)),"SETUP_ARGUMENTS_REQUIRED",2)
            result=setup(profile_id=args.profile,profile_dir=args.profile_dir,root_path=args.root,
                uv_path=args.uv,wheel_path=args.wheel,offline=args.offline,slot=args.slot)
        print(json.dumps(result,sort_keys=True))
        return 0
    except StoreError as exc:
        print(json.dumps({"status":"error","code":exc.code,"reason":exc.reason}))
        return exc.code
    except (OSError,ValueError,TypeError,KeyError):
        print('{"status":"error","code":4,"reason":"SETUP_IO_OR_METADATA_ERROR"}')
        return 4
    except KeyboardInterrupt:
        return 9

if __name__=="__main__":
    raise SystemExit(main())
