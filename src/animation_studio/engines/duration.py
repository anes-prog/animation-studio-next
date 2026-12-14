"""Shared development duration policy. No increase to the approved baseline."""
FPS=30
MIN_SCENE_FRAMES=450
MAX_SCENE_FRAMES=600
EXTENDED_MAX_SCENE_FRAMES=620
MIN_VIDEO_FRAMES=1800
MAX_VIDEO_FRAMES=2400
PROBE_MIN_FRAMES=60
PROBE_MAX_FRAMES=120

def scene_frame_bounds(budget_id="pilot_math_2d_v1", *, engine="manim_ce", probe=False):
    if engine not in {"manim_ce","pycairo","physics_scipy","vtk_3d"}:
        raise ValueError("ENGINE_ID")
    if budget_id not in {"pilot_math_2d_v1","pilot_math_2d_extended_v1"}:
        raise ValueError("ENGINE_BUDGET_ID")
    if probe:
        if engine!="vtk_3d" or budget_id!="pilot_math_2d_v1":
            raise ValueError("ENGINE_PROBE_BUDGET")
        return PROBE_MIN_FRAMES,PROBE_MAX_FRAMES
    if budget_id=="pilot_math_2d_extended_v1":
        if engine!="manim_ce":raise ValueError("ENGINE_EXTENDED_NOT_QUALIFIED")
        return MIN_SCENE_FRAMES,EXTENDED_MAX_SCENE_FRAMES
    return MIN_SCENE_FRAMES,MAX_SCENE_FRAMES

def valid_scene_frames(n,budget_id="pilot_math_2d_v1", *, engine="manim_ce",probe=False):
    lo,hi=scene_frame_bounds(budget_id,engine=engine,probe=probe)
    return type(n) is int and lo<=n<=hi
