"""Read-only inventory and preflight. No install, import of engines, or process launch."""
from dataclasses import dataclass
import hashlib
import importlib.metadata
import math
import os
from pathlib import Path
import platform
import shutil
import sys

from .registry import Profile
from ..contracts.semantic import resource


@dataclass(frozen=True, slots=True)
class Inventory:
    platform: str
    architecture: str
    python: tuple[int,int]
    cpu_threads: float | None
    available_memory_bytes: int | None
    free_scratch_bytes: int | None
    lock_sha256: str | None
    packages: tuple[tuple[str,str | None], ...]
    executables: tuple[tuple[str,bool], ...]


def linux_capacity():
    """Read host availability and all ancestor cgroup-v2 limits; unknown fails closed."""
    try:
        mem = next(line for line in Path("/proc/meminfo").read_text().splitlines()
                   if line.startswith("MemAvailable:"))
        memory = [int(mem.split()[1])*1024]
        cpu = [float(len(os.sched_getaffinity(0)))]
        root = Path("/sys/fs/cgroup")
        if not (root/"cgroup.controllers").is_file():
            return None,None
        rel = next(line.split(":",2)[2] for line in Path("/proc/self/cgroup").read_text().splitlines()
                   if line.startswith("0::"))
        leaf = root / rel.lstrip("/")
        if not leaf.is_dir() or ".." in leaf.parts:
            return None,None
        for group in (leaf,*leaf.parents):
            if group != root and root not in group.parents:
                break
            lim = group/"memory.max"
            if lim.is_file():
                value = lim.read_text().strip()
                if value != "max":
                    memory.append(max(0,int(value)-int((group/"memory.current").read_text())))
            quota = group/"cpu.max"
            if quota.is_file():
                count, period = quota.read_text().split()
                if count != "max":
                    cpu.append(int(count)/int(period))
        return min(cpu),min(memory)
    except (OSError,ValueError,StopIteration,AttributeError,ZeroDivisionError):
        return None,None


def lock_digest(path):
    if path is None:
        return None
    try:
        path=Path(path)
        if not path.is_file():
            return None
        with path.open("rb") as stream:
            data=stream.read(2_000_001)
        return hashlib.sha256(data).hexdigest() if len(data)<=2_000_000 else None
    except OSError:
        return None


def inspect(profile: Profile, *, lock_file=None, scratch_dir=None):
    system=platform.system()
    if system=="Windows":
        from ..runtime.windows_job import capacity
        cpu,memory=capacity()
    else:
        cpu,memory=linux_capacity() if system=="Linux" else (None,None)
    try:
        scratch=Path(scratch_dir) if scratch_dir is not None else Path.cwd()
        disk=shutil.disk_usage(scratch).free if scratch.is_dir() else None
    except OSError:
        disk=None
    packages=[]
    for name,_ in profile.packages:
        try:
            version=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            version=None
        packages.append((name,version))
    return Inventory(system,platform.machine(),sys.version_info[:2],cpu,memory,disk,
                     lock_digest(lock_file),tuple(packages),
                     tuple((n,shutil.which(n) is not None) for n in profile.executables))


def preflight(profile: Profile, inventory: Inventory):
    """Returns all blockers, in deterministic order. Presence is not executable verification."""
    policy=resource("budgets.example.json")
    p=policy["preflight"]
    blockers=[]
    def check(ok,code,reason):
        if not ok:
            blockers.append((code,reason))
    check(inventory.platform==profile.platform and inventory.architecture==profile.architecture,
          3,"UNSUPPORTED_PLATFORM")
    check(inventory.python==profile.python,4,"PYTHON_VERSION_MISMATCH")
    check(inventory.lock_sha256==profile.lock_sha256,4,"LOCK_MISSING_OR_MISMATCH")
    versions=dict(inventory.packages)
    for name,version in profile.packages:
        check(versions.get(name)==version,4,"PACKAGE_VERSION_"+name.upper())
    executables=dict(inventory.executables)
    for name in profile.executables:
        check(executables.get(name) is True,4,"EXECUTABLE_MISSING_"+name.upper())
    cpu=inventory.cpu_threads
    check(type(cpu) in (int,float) and math.isfinite(cpu) and cpu>=p["min_effective_cpu_threads"],
          5,"CPU_UNKNOWN_OR_INSUFFICIENT")
    for value,key,reason in (
        (inventory.available_memory_bytes,"min_available_memory_bytes","MEMORY_UNKNOWN_OR_INSUFFICIENT"),
        (inventory.free_scratch_bytes,"min_free_scratch_bytes","SCRATCH_UNKNOWN_OR_INSUFFICIENT")):
        check(type(value) is int and value>=p[key],5,reason)
    return tuple(sorted(set(blockers)))
