"""Trusted development setup profiles. Never accept package names from a job."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tomllib

from ..engines.registry import MATH_2D
from ..engines.preflight import lock_digest,linux_capacity
from ..contracts.semantic import resource
from .locks import StoreError,require,plain
from .portability import native_profile,clean_env

# Core runtime is separate from the reviewed native uv lock. Exact versions
# from the accepted N02 environment; distribution hashes are not pinned here.
CORE={"jsonschema":"4.26.0","attrs":"26.1.0","jsonschema-specifications":"2025.9.1",
      "referencing":"0.37.0","rpds-py":"2026.9.1","typing-extensions":"4.16.0"}
PROJECT_BLOB="a859cfb8abe49bcd71345f24c46ee89bdf77e323"
UV_VERSION="0.10.0"
WHEEL_NAME="animation_studio_next-0.1.0-py3-none-any.whl"
SYSTEM_PATH="/usr/bin:/bin"

def sha(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):
            h.update(block)
    return h.hexdigest()

def profile_for(name):
    require(name==MATH_2D.id,"PROFILE_NOT_QUALIFIED",3)
    return native_profile(MATH_2D)

def read_profile(directory,profile):
    directory=Path(directory).absolute()
    plain(directory,directory=True)
    lock=directory/"uv.lock"; project=directory/"pyproject.toml"
    plain(lock);plain(project)
    require(lock_digest(lock)==profile.lock_sha256,"LOCK_MISSING_OR_MISMATCH",4)
    raw=project.read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    require(blob==PROJECT_BLOB,"PROFILE_PROJECT_MISMATCH",4)
    data=tomllib.loads(lock.read_text(encoding="utf-8"))
    versions={p["name"]:p["version"] for p in data["package"] if "virtual" not in p["source"]}
    require(all(versions.get(n)==v for n,v in profile.packages),"PROFILE_LOCK_INCONSISTENT",4)
    for n,v in CORE.items():
        require(n not in versions or versions[n]==v,"CORE_LOCK_CONFLICT",4)
    return {**versions,**CORE,"animation-studio-next":"0.1.0"}

def system_inventory(profile,root):
    p=resource("budgets.example.json")["preflight"]
    require(platform.system()==profile.platform and platform.machine()==profile.architecture,"UNSUPPORTED_PLATFORM",3)
    require(sys.version_info[:2]==profile.python,"PYTHON_3_12_REQUIRED",4)
    if profile.platform=="Windows":
        from .windows_job import capacity
        cpu,mem=capacity()
    else:
        cpu,mem=linux_capacity()
    require(cpu is not None and cpu>=p["min_effective_cpu_threads"],"CPU_UNKNOWN_OR_INSUFFICIENT",5)
    require(mem is not None and mem>=p["min_available_memory_bytes"],"MEMORY_UNKNOWN_OR_INSUFFICIENT",5)
    require(shutil.disk_usage(root).free>=p["min_free_scratch_bytes"]+p["max_installed_plus_cache_bytes"],"SETUP_DISK_RESERVE_INSUFFICIENT",5)
    env=clean_env(root,root,media=True) if profile.platform=="Windows" else {"PATH":SYSTEM_PATH,"LANG":"C.UTF-8"}
    def probe(name,argv,missing):
        try:
            return subprocess.check_output(argv,env=env,stderr=subprocess.STDOUT,timeout=8,text=True).splitlines()[0]
        except (OSError,subprocess.SubprocessError,IndexError) as exc:
            raise StoreError(4,missing) from exc
    details={}
    names=("ffmpeg","ffprobe") if profile.platform=="Windows" else ("ffmpeg","ffprobe","pkg-config","fc-match","gcc","g++","make")
    for name in names:
        path=shutil.which(name,path=env["PATH"])
        require(path is not None,"SYSTEM_MISSING_"+name.upper().replace("-","_"),4)
        details[name]=probe(name,[path,"-version" if name in ("ffmpeg","ffprobe") else "--version"],"SYSTEM_PROBE_FAILED_"+name.upper())
    if profile.platform=="Windows":
        details["python"]=platform.python_version()
        details["python_sha256"]=sha(Path(sys.executable).resolve())
        details["platform"]="Windows-"+platform.machine()
        details["os_release"]=platform.version()
        details["native_bindings"]="binary_wheels_import_probe_required"
        return details
    for lib in ("cairo","pango","pangocairo"):
        details[lib]=probe(lib,["/usr/bin/pkg-config","--modversion",lib],"SYSTEM_MISSING_"+lib.upper()+"_DEV")
    font=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    require(font.is_file(),"SYSTEM_MISSING_FONTS_DEJAVU_CORE",4)
    selected=probe("font",["/usr/bin/fc-match","-f","%{file}","DejaVu Sans"],"SYSTEM_FONTCONFIG_FAILED")
    require(Path(selected).resolve()==font.resolve(),"SYSTEM_FONT_MISMATCH",4)
    details["font_sha256"]=sha(font)
    details["python"]=platform.python_version()
    details["python_sha256"]=sha(Path(sys.executable).resolve())
    details["libc"]=list(platform.libc_ver())
    details["platform"]=platform.system()+"-"+platform.machine()
    details["os_release"]=sha("/etc/os-release")
    return details
