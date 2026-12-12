"""Typed, immutable protocol boundary models; no I/O or rendering."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Literal
import json
import hashlib
from validate_protocol_v1 import ResolvedJob, validate_envelope, canonical_value, require


def encoded(data: dict[str, Any]) -> bytes:
    return json.dumps(canonical_value(data), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


@dataclass(frozen=True, slots=True)
class SceneModel:
    scene_id: str
    duration_frames: int
    required_capabilities: tuple[str, ...]
    object_ids: tuple[str, ...]
    event_ids: tuple[str, ...]
    canonical_bytes: bytes

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.canonical_bytes).hexdigest()


def scenes(job: ResolvedJob) -> tuple[SceneModel, ...]:
    """Expose typed scene handles from an already validated job."""
    return tuple(SceneModel(s["scene_id"], s["duration_frames"], tuple(s["required_capabilities"]),
                            tuple(o["id"] for o in s["objects"]), tuple(e["id"] for e in s["events"]),
                            encoded(s)) for s in job.as_dict()["scenes"])


@dataclass(frozen=True, slots=True)
class AssetModel:
    asset_id: str
    relative_path: str
    media_type: str
    byte_count: int
    sha256: str
    kind: str
    review_status: str
    allowed_use: str
    canonical_bytes: bytes


def assets(job: ResolvedJob) -> tuple[AssetModel, ...]:
    return tuple(AssetModel(a["asset_id"], a["relative_path"], a["media_type"], a["byte_count"],
                            a["sha256"], a["kind"], a["review_status"], a["allowed_use"],
                            encoded(a)) for a in job.as_dict()["asset_manifest"])


@dataclass(frozen=True, slots=True)
class NarrationModel:
    segment_id: str
    scene_id: str
    text: str
    claim_ids: tuple[str, ...]
    word_ids: tuple[str, ...]
    sample_count: int
    wav_asset_id: str
    manifest_bytes: bytes


def narration(job: ResolvedJob) -> tuple[NarrationModel, ...]:
    data = job.as_dict()
    manifests = {m["segment_id"]: m for m in data["tts_manifests"]}
    return tuple(NarrationModel(n["segment_id"], n["scene_id"], n["text"], tuple(n["claim_ids"]),
                                tuple(n["word_ids"]), manifests[n["segment_id"]]["sample_count"],
                                manifests[n["segment_id"]]["wav_asset_id"],
                                encoded(manifests[n["segment_id"]])) for n in data["narration"])


@dataclass(frozen=True, slots=True)
class TimelineModel:
    total_frames: int
    total_samples: int
    source_sample_count: int
    pad_samples: int
    canonical_bytes: bytes


def timeline(job: ResolvedJob) -> TimelineModel | None:
    t = job.as_dict()["timeline"]
    return None if t is None else TimelineModel(t["total_frames"], t["total_samples"],
                                               t["source_sample_count"], t["pad_samples"], encoded(t))


@dataclass(frozen=True, slots=True)
class BudgetModel:
    schema_version: Literal["1.0"]
    budget_id: str
    max_document_bytes: int
    max_depth: int
    max_frames: int
    max_objects: int
    max_events: int
    max_points: int
    max_assets: int
    max_asset_bytes: int
    max_wall_seconds: int
    max_rss_bytes: int
    max_scratch_bytes: int
    max_threads: int

    @classmethod
    def parse(cls, raw: bytes) -> BudgetModel:
        return cls(**canonical_value(validate_envelope(raw, "budget")))


@dataclass(frozen=True, slots=True)
class ErrorModel:
    code: int
    phase: str
    message: str
    scene_id: str | None
    retryable: bool
    evidence_path: str

    @classmethod
    def parse(cls, raw: bytes) -> ErrorModel:
        return cls(**canonical_value(validate_envelope(raw, "error")))


@dataclass(frozen=True, slots=True)
class WorkerInputModel:
    schema_version: Literal["1.0"]
    job_id: str
    scene_id: str
    job_sha256: str
    scene_sha256: str
    profile_id: str
    profile_lock_sha256: str
    renderer_commit: str
    asset_ids: tuple[str, ...]
    render_mode: Literal["preview", "final"]
    expected_frames: int
    budget_id: str

    @classmethod
    def parse(cls, raw: bytes) -> WorkerInputModel:
        d = canonical_value(validate_envelope(raw, "worker_input"))
        d["asset_ids"] = tuple(d["asset_ids"])
        return cls(**d)

    def bind(self, job: ResolvedJob) -> SceneModel:
        """Check identity against the actual job before dispatch; registry later."""
        d = job.as_dict()
        selected = next((s for s in scenes(job) if s.scene_id == self.scene_id), None)
        require(selected is not None, "unknown worker scene")
        require(self.job_id == job.job_id and self.job_sha256 == job.sha256, "worker job identity")
        require(self.scene_sha256 == selected.sha256 and self.expected_frames == selected.duration_frames, "worker scene identity")
        require(self.renderer_commit == d["renderer_commit"] and self.budget_id == d["budget_id"], "worker renderer/budget identity")
        require(set(self.asset_ids) <= {a.asset_id for a in assets(job)}, "unknown worker asset")
        return selected


@dataclass(frozen=True, slots=True)
class WorkerResultModel:
    job_id: str
    scene_id: str
    job_sha256: str
    scene_sha256: str
    status: Literal["succeeded", "failed", "blocked", "canceled"]
    frame_count: int | None
    error: ErrorModel | None
    canonical_bytes: bytes

    @classmethod
    def parse(cls, raw: bytes) -> WorkerResultModel:
        d = canonical_value(validate_envelope(raw, "worker_result"))
        error = ErrorModel(**d["error"]) if d["error"] is not None else None
        return cls(d["job_id"], d["scene_id"], d["job_sha256"], d["scene_sha256"],
                   d["status"], d["frame_count"], error, encoded(d))

    def bind(self, request: WorkerInputModel) -> None:
        """Match result to requested identity/count, not a media verification."""
        require((self.job_id, self.scene_id, self.job_sha256, self.scene_sha256) ==
                (request.job_id, request.scene_id, request.job_sha256, request.scene_sha256),
                "worker result identity")
        if self.status == "succeeded":
            require(self.frame_count == request.expected_frames, "worker result frame count")
