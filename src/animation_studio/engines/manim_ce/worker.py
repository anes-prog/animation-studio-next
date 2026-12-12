"""Trusted single-scene Cairo worker. Run only inside supervisor-owned directory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from ...contracts.semantic import validate
from .compiler import check_scene,sample

def render():
    import numpy as np
    from manim import Circle,Rectangle,Line,VMobject,tempconfig
    from manim.camera.camera import Camera
    data=validate(Path("job.json").read_bytes()).job.as_dict()
    if len(data["scenes"])!=1 or data["asset_manifest"] or data["audio_mode"]!="silent":
        raise RuntimeError("unsupported development job")
    scene=data["scenes"][0]
    check_scene(scene)
    ffmpeg=sys.argv[1]  # absolute trusted executable path, never job data
    def vec(p):
        return np.array([*p,0.0],dtype=float)
    def shape(o,s):
        kind=o["type"]
        if kind=="circle": m=Circle(radius=o["radius"])
        elif kind=="rect": m=Rectangle(width=o["width"],height=o["height"])
        elif kind=="line": m=Line(vec(o["start"]),vec(o["end"]))
        else: m=VMobject().set_points_as_corners([vec(p) for p in o["points"]])
        # Path coordinates are local to the origin; rotate and scale about it.
        m.scale(s["scale"],about_point=np.zeros(3))
        m.rotate(s["rotation_rad"],about_point=np.zeros(3))
        m.shift(vec(s["position"]))
        style=o.get("style",{})
        closed=kind in ("circle","rect")
        m.set_fill(style.get("fill","#36D5EE"),opacity=s["opacity"] if closed or "fill" in style else 0)
        m.set_stroke(style.get("stroke","#36D5EE"),width=style.get("stroke_width",2),opacity=s["opacity"])
        m.set_z_index(o.get("z_index",0))
        return m
    with tempconfig({"renderer":"cairo","pixel_width":540,"pixel_height":960,
                     "frame_width":9,"frame_height":16,"frame_rate":30,
                     "background_color":"#101820","background_opacity":1}):
        camera=Camera(pixel_width=540,pixel_height=960,frame_width=9,frame_height=16,
                      frame_rate=30,background_color="#101820",background_opacity=1)
        argv=[ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-f","rawvideo",
              "-pixel_format","rgba","-video_size","540x960","-framerate","30","-i","pipe:0",
              "-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","18",
              "-vf","setsar=1","-pix_fmt","yuv420p","-movflags","+faststart","-n","segment.mp4"]
        proc=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
        try:
            for frame in range(scene["duration_frames"]):
                states=sample(scene,frame)
                camera.reset()
                camera.capture_mobjects([shape(o,states[o["id"]]) for o in scene["objects"]])
                pixels=np.asarray(camera.pixel_array,dtype=np.uint8)
                if pixels.shape!=(960,540,4):
                    raise RuntimeError("unexpected frame shape")
                proc.stdin.write(pixels.tobytes())
            proc.stdin.close()
            if proc.wait()!=0:
                raise RuntimeError("encoder failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

def main():
    # Limit inherited CPU affinity for worker and all encoder descendants.
    cpus=sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,set(cpus[:2]))
    render()

if __name__=="__main__":
    try:
        main()
    except Exception:
        # Never echo job text, environment, paths or native exception details.
        print("WORKER_FAILED",file=sys.stderr)
        raise SystemExit(6)
