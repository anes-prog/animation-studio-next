"""One explicitly trusted development font, never a job-selected filesystem path."""
import hashlib
from pathlib import Path
import subprocess
from ...contracts.semantic import ValidationError

FONT_ID="dejavu_sans"
FONT_PATH=Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
FONT_FAMILY="DejaVu Sans"

def check_font_manifest(data):
    ids={o["font_id"] for s in data["scenes"] for o in s["objects"] if o["type"]=="text"}
    assets=data["asset_manifest"]
    if not ids and not assets:
        return
    if ids!={FONT_ID} or len(assets)!=1:
        raise ValidationError(3,"ASSET_OR_AUDIO_PROBE_UNSUPPORTED","/asset_manifest")
    a=assets[0]
    if not (a["asset_id"]==FONT_ID and a["kind"]=="font" and a["media_type"]=="font/ttf"
            and a["relative_path"]=="fonts/dejavu.ttf" and a["allowed_use"]=="development"
            and a["review_status"]=="approved" and a["approval_evidence_id"]=="dev_font_review"):
        raise ValidationError(3,"FONT_MANIFEST_UNSUPPORTED","/asset_manifest")

def verify_font(data):
    check_font_manifest(data)
    if not data["asset_manifest"]:
        return
    a=data["asset_manifest"][0]
    try:
        raw=FONT_PATH.read_bytes()
        selected=subprocess.check_output(["/usr/bin/fc-match","-f","%{file}",FONT_FAMILY],
                                         timeout=5,text=True).strip()
        if Path(selected).resolve()!=FONT_PATH.resolve() or len(raw)!=a["byte_count"] or hashlib.sha256(raw).hexdigest()!=a["sha256"]:
            raise ValueError("font mismatch")
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        raise ValidationError(4,"TRUSTED_FONT_MISSING_OR_MISMATCH","/asset_manifest") from exc
