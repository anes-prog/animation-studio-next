"""Trusted platform-specific primitives; no automatic installer or privilege escalation."""
from dataclasses import replace
import os
from pathlib import Path
import platform
import shutil
from .locks import require

def native_profile(profile):
    if platform.system()=="Windows":
        return replace(profile,platform="Windows",architecture="AMD64")
    return profile

def clean_env(home,temp,*,media=False):
    home=str(home);temp=str(temp)
    env={"HOME":home,"TMPDIR":temp,"PATH":"/usr/bin:/bin","LANG":"C.UTF-8"}
    if os.name=="nt":
        root=os.environ.get("SystemRoot")
        require(bool(root) and Path(root).is_dir(),"WINDOWS_SYSTEMROOT_MISSING",4)
        path=[str(Path(root)/"System32"),root]
        if media:
            for name in ("ffmpeg","ffprobe"):
                p=shutil.which(name)
                require(p is not None,"SYSTEM_MISSING_"+name.upper(),4)
                path.append(str(Path(p).resolve().parent))
        env.update(SystemRoot=root,WINDIR=root,USERPROFILE=home,TEMP=temp,TMP=temp,
                   PATH=os.pathsep.join(dict.fromkeys(path)),LOCALAPPDATA=home,APPDATA=home)
    return env

def python_path(envdir):
    return envdir/("venv/Scripts/python.exe" if os.name=="nt" else "venv/bin/python")
