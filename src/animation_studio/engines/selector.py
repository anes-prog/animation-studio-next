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


def supported(scene):
    # Initial subset deliberately narrower than the design catalog. Later
    # qualification expands this list; no silent conversion to static imagery.
    objects={o["id"]:o for o in scene["objects"]}
    if any(o["type"] not in {"circle","rect","line","polyline","curve"} for o in objects.values()):
        return False
    if scene["camera"]["type"]!="fixed":
        return False
    if any(e["op"] not in {"create","fade","move","rotate","scale","animate_variable"} for e in scene["events"]):
        return False
    if any(r["type"]!="orbit" for r in scene["relations"]):
        return False
    if any(m["kind"] not in {"orbit","move","rotate","scale"} for m in scene["expected_motion"]):
        return False
    # Orbit endpoints may not have concurrent geometry or motion changes until
    # composition semantics are implemented. Allow only the variable driver.
    endpoints={r[k] for r in scene["relations"] for k in ("child","center")}
    if any(e["target_id"] in endpoints for e in scene["events"]):
        return False
    return True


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
    if data["audio_mode"]!="silent" or data["asset_manifest"]:
        raise ValidationError(3,"ASSET_OR_AUDIO_PROBE_UNSUPPORTED","/asset_manifest")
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
