"""Run real platform bootstrap, warm reuse, and verified orbit preview."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from animation_studio.runtime.portability import clean_env

def run(argv,**kw):
    result=subprocess.run([str(a) for a in argv],check=False,capture_output=True,text=True,encoding="utf-8",errors="replace",**kw)
    print(result.stdout[-65536:],flush=True)
    if result.returncode:
        print(result.stderr[-65536:],file=sys.stderr,flush=True)
        result.check_returncode()
    return result.stdout

def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path);p.add_argument("wheel",type=Path);p.add_argument("revision")
    a=p.parse_args()
    a.root.mkdir()
    evidence=a.root/"evidence";evidence.mkdir()
    owned=a.root/"owned setup"
    repo=Path(__file__).resolve().parents[1]
    uv=shutil.which("uv")
    if os.name=="nt":
        args=["pwsh","-NoProfile","-File",repo/"tools/bootstrap.ps1","-Python",sys.executable,
              "-Uv",uv,"-Wheel",a.wheel,"-Root",owned]
    else:
        args=["bash",repo/"tools/bootstrap.sh",sys.executable,uv,a.wheel,owned]
    try:
        cold=json.loads(run(args,timeout=490).splitlines()[-1])
        warm=json.loads(run(args,timeout=490).splitlines()[-1])
    except subprocess.CalledProcessError:
        # This driver is only for public synthetic qualification. No secrets or real jobs.
        log=owned/"setup-failure.log"
        if log.is_file():
            print("N03_SETUP_FAILURE_LOG="+log.read_bytes()[:65536].decode("utf-8",errors="replace"),flush=True)
        raise
    assert cold["status"]=="installed" and warm["status"]=="reused"
    assert cold["fingerprint"]==warm["fingerprint"] and cold["packages"]==warm["packages"]
    assert warm["install_commands"]==0
    for name,data in (("cold",cold),("warm",warm)):
        (evidence/(name+".json")).write_text(json.dumps(data,indent=2),encoding="utf-8")
    py=cold["python"];work=a.root/"render work";work.mkdir()
    home=a.root/"isolated home";home.mkdir()
    job=a.root/"job.json"
    run([py,repo/"tools/verify_n02_01_probe.py","prepare",repo/"examples/contracts/orbit-v1.json",job,a.revision],timeout=30)
    env=clean_env(home,home,media=True)
    env["UV_OFFLINE"]="1"
    env["OPENBLAS_NUM_THREADS"]="2"
    env["OMP_NUM_THREADS"]="2"
    result=json.loads(run([py,"-I","-m","animation_studio.engines.manim_ce.supervisor",job,
       "--work-dir",work,"--lock-file",repo/"profiles/math-2d/uv.lock","--renderer-commit",a.revision,
       "--development-probe"],env=env,timeout=200).splitlines()[-1])
    run([py,repo/"tools/verify_n02_01_probe.py","verify",work,evidence/"render"],env=env,timeout=60)
    # Verify the checkpoint again after reopening, independently of original render.
    run([py,"-I","-c","from animation_studio.runtime.store import RunStore; import sys; s=RunStore(sys.argv[1],'n02_orbit'); s.__enter__(); assert s.verify()['succeeded']==1; s.__exit__(None,None,None); print('CHECKPOINT_REOPEN=PASS')",work],env=env,timeout=30)
    report={"platform":platform.platform(),"python":platform.python_version(),"setup":cold,"warm":warm,
            "render":result,"checkpoint_reopen":"PASS","network_isolation":"NOT_TESTED_PLATFORM_PROBE",
            "font_assets":"BLOCKED_WINDOWS" if os.name=="nt" else "NOT_USED","production_approved":False}
    (evidence/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("N03_PLATFORM="+json.dumps(report,sort_keys=True))
    for path in sorted(evidence.rglob("*")):
        if path.is_file():print(hashlib.sha256(path.read_bytes()).hexdigest()+"  "+path.relative_to(evidence).as_posix())
if __name__=="__main__":main()
