"""Trusted single-scene Cairo worker. Run only inside supervisor-owned directory."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from ...contracts.semantic import validate
from .compiler import check_scene,sample,camera_state
from .objects import factory
from .fonts import verify_font

def dimensions(mode):
    if mode=="preview": return (540,960)
    if mode=="final": return (1080,1920)
    raise ValueError("unsupported resolution")

def render(mode="preview"):
    data=validate(Path("job.json").read_bytes()).job.as_dict()
    if len(data["scenes"])!=1 or data["audio_mode"]!="silent":
        raise RuntimeError("unsupported development job")
    scene=data["scenes"][0]
    check_scene(scene)
    verify_font(data)
    render_graph(scene,sys.argv[1],mode)


def render_graph(scene,ffmpeg,mode="preview"):
    """Native frame renderer for a trusted, separately admitted scene.\n\n    The normal worker still requires its existing validated fixture job.\n    Private development callers must enforce their own admission and budget.\n    """
    width,height=dimensions(mode)
    check_scene(scene)
    import numpy as np
    from manim import tempconfig
    from manim.camera.camera import Camera
    with tempconfig({"renderer":"cairo","pixel_width":width,"pixel_height":height,
                     "frame_width":9,"frame_height":16,"frame_rate":30,
                     "background_color":"#101820","background_opacity":1}):
        from ...quality.layout import indices,inspect_layout,summarize
        layout_indices=set(indices(scene["duration_frames"]))
        layout_samples=[]
        build=factory(scene)
        camera=None
        last_camera=None
        argv=[ffmpeg,"-hide_banner","-loglevel","error","-nostdin","-f","rawvideo",
              "-pixel_format","rgba","-video_size",f"{width}x{height}","-framerate","30","-i","pipe:0",
              "-an","-c:v","libx264","-threads","2","-preset","veryfast","-crf","18",
              "-vf","setsar=1","-pix_fmt","yuv420p","-movflags","+faststart","-n","segment.mp4"]
        proc=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL)
        try:
            for frame in range(scene["duration_frames"]):
                states=sample(scene,frame)
                pose=camera_state(scene,frame)
                if camera is None or pose!=last_camera:
                    camera=Camera(pixel_width=width,pixel_height=height,frame_width=9/pose["zoom"],frame_height=16/pose["zoom"],
                                  frame_center=np.array([*pose["position"],0.0]),frame_rate=30,
                                  background_color="#101820",background_opacity=1)
                    last_camera=pose
                camera.reset()
                bounds=[] if frame in layout_indices else None
                camera.capture_mobjects(build(states,bounds_sink=bounds))
                if bounds is not None:
                    layout_samples.append({"frame":frame,**inspect_layout(bounds,pose)})
                pixels=np.asarray(camera.pixel_array,dtype=np.uint8)
                if pixels.shape!=(height,width,4):
                    raise RuntimeError("unexpected frame shape")
                proc.stdin.write(pixels.tobytes())
            proc.stdin.close()
            if proc.wait()!=0:
                raise RuntimeError("encoder failed")
            Path("layout.json").write_text(json.dumps(summarize(scene,layout_samples),sort_keys=True),encoding="utf-8")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

def main():
    # Limit inherited CPU affinity for worker and all encoder descendants.
    if os.name=="posix":
        cpus=sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0,set(cpus[:2]))
    elif os.name!="nt":
        raise RuntimeError("unsupported platform")
    mode=sys.argv[3] if len(sys.argv)>3 else "preview"
    render(mode)
    verify_media(sys.argv[1],sys.argv[2],mode)

def verify_media(ffmpeg,ffprobe,mode="preview"):
    width,height=dimensions(mode)
    from fractions import Fraction
    job=validate(Path("job.json").read_bytes()).job
    expected=job.total_frames
    raw=subprocess.check_output([ffprobe,"-v","error","-select_streams","v:0",
        "-show_streams","-show_frames","-show_entries",
        "stream=width,height,codec_name,pix_fmt,sample_aspect_ratio,r_frame_rate,avg_frame_rate,time_base:frame=best_effort_timestamp",
        "-of","json","segment.mp4"],timeout=30)
    info=json.loads(raw)
    streams=info["streams"]
    s=streams[0]
    if len(streams)!=1 or (s["width"],s["height"],s["codec_name"],s["pix_fmt"],s["sample_aspect_ratio"])!=(width,height,"h264","yuv420p","1:1"):
        raise RuntimeError("media shape")
    if Fraction(s["r_frame_rate"])!=30 or Fraction(s["avg_frame_rate"])!=30:
        raise RuntimeError("frame rate")
    frames=info["frames"]
    times=[int(f["best_effort_timestamp"])*Fraction(s["time_base"]) for f in frames]
    if len(times)!=expected or any(t!=Fraction(i,30) for i,t in enumerate(times)):
        raise RuntimeError("frame grid")
    subprocess.run([ffmpeg,"-hide_banner","-loglevel","error","-xerror","-nostdin",
                    "-threads","2","-i","segment.mp4","-f","null","-"],
                   check=True,timeout=40)
    path=Path("segment.mp4")
    h=hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1048576),b""):
            h.update(chunk)
    result={"job_sha256":job.sha256,"scene_id":job.scene_ids[0],"frame_count":expected,
            "width":width,"height":height,"fps":"30/1","sar":"1:1","codec":"h264",
            "pixel_format":"yuv420p","decode":"PASS","pts":"PASS",
            "sha256":h.hexdigest(),"bytes":path.stat().st_size}
    Path("worker.json").write_text(json.dumps(result,sort_keys=True),encoding="utf-8")

if __name__=="__main__":
    try:
        main()
    except Exception:
        # Never echo job text, environment, paths or native exception details.
        print("WORKER_FAILED",file=sys.stderr)
        raise SystemExit(6)
