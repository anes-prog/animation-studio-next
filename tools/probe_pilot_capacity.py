"""Read-only Linux synthetic development capacity probe; no install or render."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    p = Path(path)
    return p.read_text().strip() if p.is_file() else None


def cgroup_limits():
    # Include inherited v2 limits, not only the process's leaf cgroup.
    root = Path("/sys/fs/cgroup")
    raw = read("/proc/self/cgroup")
    if not raw or not (root / "cgroup.controllers").is_file():
        raise RuntimeError("cgroup v2 inventory unavailable")
    relative = next(line.split(":", 2)[2] for line in raw.splitlines() if line.startswith("0::"))
    leaf = root / relative.lstrip("/")
    if not leaf.is_dir():
        raise RuntimeError("process cgroup unavailable")
    memory, cpu = [], []
    for group in (leaf, *leaf.parents):
        if group != root and root not in group.parents:
            break
        limit, current = read(group / "memory.max"), read(group / "memory.current")
        if limit and limit != "max":
            if current is None:
                raise RuntimeError("memory.current unavailable")
            memory.append(max(0, int(limit) - int(current)))
        quota = read(group / "cpu.max")
        if quota:
            count, period = quota.split()
            if count != "max":
                cpu.append(int(count) / int(period))
    return memory, cpu


def version(name):
    path = shutil.which(name)
    if not path:
        return None
    proc = subprocess.run([path, "-version"], capture_output=True, text=True, timeout=10, check=True)
    return proc.stdout.splitlines()[0]


def main():
    config = json.loads((ROOT / "config/budgets.example.json").read_text())
    p = config["preflight"]
    info = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    host_memory = int(info["MemAvailable"].split()[0]) * 1024
    memory_limits, cpu_limits = cgroup_limits()
    affinity = len(os.sched_getaffinity(0))
    data = {
        "scope": "CAPACITY_ONLY_NOT_RENDERER_READINESS",
        "os": platform.platform(), "arch": platform.machine(),
        "python": platform.python_version(),
        "host_available_memory_bytes": host_memory,
        "cgroup_available_memory_bounds_bytes": memory_limits,
        "effective_available_memory_bytes": min([host_memory] + memory_limits),
        "affinity_cpus": affinity, "cgroup_cpu_limits": cpu_limits,
        "effective_cpu_threads": min([affinity] + cpu_limits),
        "free_scratch_bytes": shutil.disk_usage(ROOT).free,
        "ffmpeg": version("ffmpeg"), "ffprobe": version("ffprobe"),
        "actual_manim_setup": "NOT_RUN",
        "actual_render": "NOT_RUN",
    }
    data["checks"] = {
        "linux_x86_64": platform.system() == "Linux" and platform.machine() == "x86_64",
        "python_312": sys.version_info[:2] == (3, 12),
        "memory": data["effective_available_memory_bytes"] >= p["min_available_memory_bytes"],
        "cpu": data["effective_cpu_threads"] >= p["min_effective_cpu_threads"],
        "scratch": data["free_scratch_bytes"] >= p["min_free_scratch_bytes"],
        "approval_recorded": config["status"] == "USER_APPROVED_PENDING_TARGET_PREFLIGHT" and config["approval"] is not None,
        "no_paid_or_live": not p["paid_services"] and p["api_requests"] == 0 and not p["production"],
    }
    # ffmpeg/ffprobe can be absent on a fresh runner; this is recorded, and
    # actual setup/dependency preflight must fail closed until installed.
    data["result"] = "PASS_CAPACITY_SCOPE" if all(data["checks"].values()) else "FAIL"
    print("R04_CAPACITY_JSON=" + json.dumps(data, sort_keys=True), flush=True)
    return 0 if data["result"] == "PASS_CAPACITY_SCOPE" else 1


if __name__ == "__main__":
    sys.exit(main())
