"""Trusted profile registry. No renderer imports, discovery or package installation."""
from dataclasses import dataclass, replace

@dataclass(frozen=True, slots=True)
class Profile:
    id: str
    priority: int
    status: str
    platform: str
    architecture: str
    python: tuple[int,int]
    lock_sha256: str
    budget_id: str
    capabilities: frozenset[str]
    packages: tuple[tuple[str,str], ...]
    executables: tuple[str,...]
    adapter: str

# Only a narrow development subset is currently eligible for selection.
# Candidate selection is not feature qualification or permission to render.
MATH_2D = Profile(
    "math-2d", 100, "candidate", "Linux", "x86_64", (3,12),
    "768014becc4a9db7261d2192ada9687f1c8c192c183ac6955e733f92a1d3afc6",
    "pilot_math_2d_v1", frozenset(("geometry","continuous_motion","graph","group","text","style","morph","camera")),
    (("manim","0.22.1"),("numpy","2.4.2"),("manimpango","0.7.1"),("pycairo","1.29.2")), ("ffmpeg","ffprobe"), "manim_ce",
)
MATH_2D_EXTENDED = replace(MATH_2D, id="math-2d-extended", budget_id="pilot_math_2d_extended_v1")
PROFILES = (MATH_2D, MATH_2D_EXTENDED)

def registry():
    return tuple(sorted(PROFILES,key=lambda p:(p.priority,p.id)))
