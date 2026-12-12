"""Deterministic per-scene selection, no dispatch or fallback."""
from dataclasses import dataclass
from .registry import registry
from .preflight import preflight
from ..contracts.semantic import validate, ValidationError

@dataclass(frozen=True, slots=True)
class Selection:
    job_sha256: str
    profiles: tuple[str,...]
    adapters: tuple[str,...]
    mode: str
    render_ready: bool = False


from .manim_ce.support import supported
from .manim_ce.fonts import check_font_manifest


def select(raw: bytes, inventories, *, development_probe=False, profiles=None):
    """Trusted caller supplies fresh inventory per registry ID. Never executes."""
    checked=validate(raw)
    data=checked.job.as_dict()
    catalog=registry() if profiles is None else tuple(sorted(profiles,key=lambda p:(p.priority,p.id)))
    if not catalog:
        raise ValidationError(3,"NO_PROFILE","/scenes")
    if development_probe is not True:
        # No production profile is approved in this release.
        raise ValidationError(3,"PROFILE_NOT_APPROVED","/scenes")
    if checked.legacy_fixture_budget:
        raise ValidationError(5,"LEGACY_FIXTURE_NOT_EXECUTABLE","/budget_id")
    if data["audio_mode"]!="silent":
        raise ValidationError(3,"ASSET_OR_AUDIO_PROBE_UNSUPPORTED","/asset_manifest")
    check_font_manifest(data)
    chosen=[]
    for i,scene in enumerate(data["scenes"]):
        pointer=f"/scenes/{i}"
        if not supported(scene):
            raise ValidationError(3,"UNSUPPORTED_COMBINATION",pointer)
        eligible=[p for p in catalog if p.status in ("candidate","approved")
                  and p.budget_id==checked.budget_id
                  and set(checked.scene_capabilities[i])<=p.capabilities]
        if not eligible:
            raise ValidationError(3,"NO_CAPABILITY_PROFILE",pointer)
        # Select by trusted priority before preflight. Never fall through to
        # another engine when the chosen profile has missing dependencies.
        profile=eligible[0]
        if profile.id not in inventories:
            raise ValidationError(4,"INVENTORY_MISSING",pointer)
        blockers=preflight(profile,inventories[profile.id])
        if blockers:
            code,reason=blockers[0]
            raise ValidationError(code,reason,pointer)
        chosen.append(profile)
    return Selection(checked.job.sha256,tuple(p.id for p in chosen),
                     tuple(p.adapter for p in chosen),"development_candidate_only")
