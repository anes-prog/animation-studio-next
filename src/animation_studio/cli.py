"""N01.01: read-only CLI boundary; never launches a renderer or network request."""
from __future__ import annotations

import argparse
from enum import IntEnum
import importlib.metadata
from importlib.resources import files
import json
from pathlib import Path
import platform
import shutil
import stat
import sys

from . import __version__


class ExitCode(IntEnum):
    OK = 0
    INVALID = 2
    UNSUPPORTED = 3
    DEPENDENCY = 4
    BUDGET = 5
    RENDER = 6
    VERIFY = 7
    CONFLICT = 8
    CANCELED = 9
    INTERNAL = 10


class CLIError(Exception):
    def __init__(self, code: ExitCode, message: str):
        self.code = code
        super().__init__(message)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse messages may include arbitrary user-supplied text.
        raise CLIError(ExitCode.INVALID, "Invalid arguments; see --help.")


def emit(payload):
    print(json.dumps(payload, sort_keys=True, ensure_ascii=True, allow_nan=False))


def failure(code, phase, message, pointer=None):
    emit({"status": "error", "code": int(code), "phase": phase,
          "message": message, "scene_id": None, "retryable": False,
          "evidence_path": None, "evidence_written": False, "json_pointer": pointer})
    return int(code)


def defaults():
    return json.loads(files("animation_studio").joinpath("defaults.json").read_text(encoding="utf-8"))


def version_of(name):
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return None


def doctor(profile, lock_file=None, scratch_dir=None):
    from .engines.registry import registry
    from .engines.preflight import inspect, preflight
    entry=next((p for p in registry() if p.id==profile),None)
    if entry is None:
        raise CLIError(ExitCode.UNSUPPORTED, "Unknown candidate profile.")
    inventory=inspect(entry,lock_file=lock_file,scratch_dir=scratch_dir)
    blockers=preflight(entry,inventory)
    emit({"status":"ok","phase":"doctor","scope":"inventory_only",
          "platform":inventory.platform,"architecture":inventory.architecture,
          "python":platform.python_version(),"profile":profile,
          "packages":{"jsonschema":version_of("jsonschema"),**dict(inventory.packages)},
          "executables":dict(inventory.executables),
          "available_memory_bytes":inventory.available_memory_bytes,
          "effective_cpu_threads":inventory.cpu_threads,"free_scratch_bytes":inventory.free_scratch_bytes,
          "lock_matches":inventory.lock_sha256==entry.lock_sha256,
          "approved_profiles":[],"render_ready":False,"network_enabled":False,
          "blockers":["PROFILE_NOT_APPROVED","WORKER_NOT_IMPLEMENTED",*[reason for _,reason in blockers]]})
    return int(ExitCode.OK)


def read_job(path, limit):
    # Do not accept streams, FIFOs or devices as job input. No output is created.
    try:
        if not stat.S_ISREG(path.stat().st_mode):
            raise CLIError(ExitCode.INVALID, "Job must be a regular file.")
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
    except OSError as exc:
        raise CLIError(ExitCode.INVALID, "Cannot read job file.") from exc
    if len(raw) > limit:
        raise CLIError(ExitCode.INVALID, "Job exceeds the document byte limit.")
    return raw


def validate(path, planning=False, development_probe=False, lock_file=None, scratch_dir=None):
    # jsonschema is the only runtime dependency; do not import render libraries.
    try:
        from .contracts.semantic import ValidationError, validate as validate_semantic
    except ImportError as exc:
        raise CLIError(ExitCode.DEPENDENCY, "Contract validation dependency unavailable.") from exc
    raw = read_job(path, defaults()["max_document_bytes"])
    try:
        checked = validate_semantic(raw)
        job = checked.job
    except ValidationError as exc:
        return failure(exc.code, 'plan' if planning else 'validate', exc.reason, exc.pointer)
    data = job.as_dict()
    result = {"status": "ok", "phase": "plan" if planning else "validate",
              "scope": "semantic_and_static_budget", "schema_version": "1.0",
              "job_sha256": job.sha256, "scene_count": len(job.scene_ids),
              "total_frames": job.total_frames, "render_ready": False,
              "budget_id": checked.budget_id, "counts": dict(checked.counts),
              "scene_capabilities": checked.scene_capabilities,
              "warnings": ["RUNTIME_PREFLIGHT_AND_ASSET_BYTES_NOT_VERIFIED"]}
    if planning:
        result["scope"] = "read_only_summary_not_execution_plan"
        result["scenes"] = [{"duration_frames": scene["duration_frames"],
                              "object_count": len(scene["objects"]),
                              "event_count": len(scene["events"])}
                             for scene in data["scenes"]]
        result["adapter_selected"] = False
        if development_probe:
            from .engines.registry import registry
            from .engines.preflight import inspect
            from .engines.selector import select
            inventory={p.id:inspect(p,lock_file=lock_file,scratch_dir=scratch_dir) for p in registry()}
            try:
                selection=select(raw,inventory,development_probe=True)
            except ValidationError as exc:
                return failure(exc.code,"plan",exc.reason,exc.pointer)
            result["scope"]="development_candidate_selection_only"
            result["adapter_selected"]=True
            result["profiles"]=selection.profiles
            result["adapters"]=selection.adapters
            result["warnings"]=["WORKER_NOT_IMPLEMENTED","NATIVE_DEPENDENCY_AND_ASSET_VERIFICATION_PENDING"]
    emit(result)
    return int(ExitCode.OK)


def parser():
    p = Parser(prog="astudio", description="Offline animation studio foundation")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("doctor", help="Read-only dependency inventory")
    d.add_argument("--profile", default="math-2d")
    d.add_argument("--json", action="store_true", help="JSON output (default)")
    d.add_argument("--lock-file",type=Path)
    d.add_argument("--scratch-dir",type=Path)
    for command in ("validate", "plan"):
        c = sub.add_parser(command, help="Contract validation" if command == "validate" else "Read-only contract summary")
        c.add_argument("job", type=Path)
        if command=="plan":
            c.add_argument("--development-probe",action="store_true")
            c.add_argument("--lock-file",type=Path)
            c.add_argument("--scratch-dir",type=Path)
    r = sub.add_parser("render", help="Unavailable: renderer not implemented")
    r.add_argument("job", type=Path)
    r.add_argument("--work-dir", type=Path, required=True)
    modes = r.add_mutually_exclusive_group(required=True)
    modes.add_argument("--preview", action="store_true")
    modes.add_argument("--final", action="store_true")
    for command in ("resume", "verify"):
        c = sub.add_parser(command, help="Unavailable: implementation pending")
        c.add_argument("directory", type=Path)
    return p


def main(argv=None):
    phase = "cli"
    try:
        args = parser().parse_args(argv)
        phase = args.command
        if phase == "doctor":
            return doctor(args.profile,args.lock_file,args.scratch_dir)
        if phase in ("validate", "plan"):
            return validate(args.job, planning=phase == "plan",
                            development_probe=getattr(args,"development_probe",False),
                            lock_file=getattr(args,"lock_file",None),scratch_dir=getattr(args,"scratch_dir",None))
        raise CLIError(ExitCode.UNSUPPORTED, "Command not implemented; no work performed.")
    except CLIError as exc:
        return failure(exc.code, phase, str(exc))
    except KeyboardInterrupt:
        return failure(ExitCode.CANCELED, phase, "Canceled.")
    except Exception:
        return failure(ExitCode.INTERNAL, phase, "Internal error; no execution authorized.")


if __name__ == "__main__":
    sys.exit(main())
