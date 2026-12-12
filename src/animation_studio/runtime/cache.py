"""Exclusive owned setup/cache root. No automatic deletion of user paths."""
import os
from pathlib import Path
import shutil
import stat
from .locks import plain,require,JobLock
from .store import atomic_write

MARKER=b"animation-studio-next:setup-root:v1\n"

def owned_root(path):
    root=Path(path).absolute()
    if not root.exists() and not root.is_symlink():
        root.mkdir(mode=0o700)
        atomic_write(root/"owner.marker",MARKER)
    plain(root,directory=True)
    require((root/"owner.marker").is_file(),"UNOWNED_SETUP_ROOT",8)
    plain(root/"owner.marker")
    require((root/"owner.marker").read_bytes()==MARKER,"UNOWNED_SETUP_ROOT",8)
    return root

def owned_dir(parent,name):
    require(name in ("cache","env-primary","env-offline-test","home","project","tmp"),"UNKNOWN_OWNED_DIRECTORY",2)
    path=parent/name
    if not path.exists() and not path.is_symlink():
        path.mkdir(mode=0o700)
    plain(path,directory=True)
    return path

def bytes_used(root):
    # Conservative sum of file lengths (hard links counted separately).
    total=0
    for parent,dirs,files in os.walk(root,followlinks=False):
        for name in dirs+files:
            try:
                s=(Path(parent)/name).lstat()
            except FileNotFoundError:
                continue
            if stat.S_ISREG(s.st_mode):
                total+=s.st_size
    return total

def clear_owned_cache(path):
    require(Path(path).is_dir(),"UNOWNED_SETUP_ROOT",8)
    root=owned_root(path)
    with JobLock(root/"setup.lock"):
        cache=root/"cache"
        if cache.exists() or cache.is_symlink():
            plain(cache,directory=True)
            require(shutil.rmtree.avoids_symlink_attacks,"CACHE_DELETE_UNSUPPORTED",3)
            shutil.rmtree(cache)
        return {"status":"cache_cleared","environments_preserved":True}
