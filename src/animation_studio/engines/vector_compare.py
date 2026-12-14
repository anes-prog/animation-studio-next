"""Restricted Pillow/Pycairo comparison; development only, no profile registration."""
import argparse
from importlib.metadata import version
from pathlib import Path
import math
import subprocess
import sys

from ..contracts.semantic import validate
from .duration import valid_scene_frames
from ..engines.manim_ce.compiler import check_scene, sample
from ..media.probe import require, video_grid

WIDTH, HEIGHT = 540, 960
VERSIONS = {"pillow": ("Pillow", "13.0.0"), "cairo": ("pycairo", "1.29.2")}
BACKGROUND = "#101820"


def admit(raw):
    job = validate(raw).job
    data = job.as_dict()
    require(data["mode"] == "fixture" and data["project_id"] == "synthetic"
            and data["audio_mode"] == "silent" and not data["asset_manifest"]
            and data["budget_id"] == "pilot_math_2d_v1" and len(data["scenes"]) == 1,
            "VECTOR_SYNTHETIC_ONLY")
    scene = data["scenes"][0]
    check_scene(scene)
    require(valid_scene_frames(job.total_frames,engine="pycairo") and scene["camera"]["type"] == "fixed"
            and scene["camera"].get("position",[0,0])==[0,0] and scene["camera"].get("zoom",1)==1
            and not scene["relations"] and not scene["variables"], "VECTOR_FIXED_CAMERA_ONLY")
    require(all(o["type"] in {"circle", "rect", "line", "polyline"} and
                o.get("opacity", 1) == 1 and o.get("scale", 1) == 1
                and o.get("rotation_rad", 0) == 0 for o in scene["objects"]),
            "VECTOR_UNSUPPORTED_OBJECT")
    require(all(e["op"] == "move" for e in scene["events"]), "VECTOR_MOVE_ONLY")
    return job, scene


def pixel(p):
    return WIDTH / 2 + 60 * p[0], HEIGHT / 2 - 60 * p[1]


def rgb(s):
    return tuple(int(s[i:i+2], 16)/255 for i in (1, 3, 5))


def shape(o, s):
    """Return explicit pixel geometry; dimensions in shared logical units."""
    x, y = pixel(s["position"])
    kind = o["type"]
    if kind == "circle":
        return kind, (x, y, 60 * o["radius"])
    if kind == "rect":
        w, h = o["width"] * 60, o["height"] * 60
        return kind, (x-w/2, y-h/2, x+w/2, y+h/2)
    points = [o["start"], o["end"]] if kind == "line" else o["points"]
    return kind, [(x+60*p[0], y-60*p[1]) for p in points]


def ordered(scene, i):
    states = sample(scene, i)
    for o in sorted(scene["objects"], key=lambda o: (states[o["id"]]["z_index"], o["id"])):
        s = states[o["id"]]
        yield shape(o, s), s


def pillow_frame(scene, i):
    from PIL import Image, ImageDraw
    # 2x supersampling; only one frame is retained.
    im = Image.new("RGB", (WIDTH*2, HEIGHT*2), BACKGROUND)
    d = ImageDraw.Draw(im)
    for (kind, g), s in ordered(scene, i):
        style = s["style"]
        width = round(style["stroke_width"]*2)
        fill = style["fill"] if s["fill_enabled"] else None
        stroke = style["stroke"] if width else None
        if kind == "circle":
            x, y, r = g
            d.ellipse(tuple(round(v*2) for v in (x-r,y-r,x+r,y+r)),
                      fill=fill, outline=stroke, width=max(1,width))
        elif kind == "rect":
            d.rectangle(tuple(round(v*2) for v in g),fill=fill,outline=stroke,width=max(1,width))
        else:
            require(not s["fill_enabled"], "VECTOR_FILLED_PATH_UNSUPPORTED")
            if stroke:
                d.line([(round(x*2),round(y*2)) for x,y in g],fill=stroke,width=width)
    return im.resize((WIDTH,HEIGHT),Image.Resampling.LANCZOS).tobytes()


def cairo_frame(scene, i, width=WIDTH, height=HEIGHT):
    import cairo
    require(sys.byteorder == "little", "CAIRO_ENDIAN_UNSUPPORTED")
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, width, height)
    ctx = cairo.Context(surface)
    ctx.set_source_rgb(*rgb(BACKGROUND));ctx.paint();ctx.scale(width/WIDTH,height/HEIGHT)
    for (kind,g),s in ordered(scene,i):
        style=s["style"]
        ctx.new_path()
        if kind=="circle":
            x,y,r=g;ctx.arc(x,y,r,0,2*math.pi)
        elif kind=="rect":
            x,y,x1,y1=g;ctx.rectangle(x,y,x1-x,y1-y)
        else:
            require(not s["fill_enabled"],"VECTOR_FILLED_PATH_UNSUPPORTED")
            ctx.move_to(*g[0])
            for p in g[1:]:ctx.line_to(*p)
        if s["fill_enabled"]:
            ctx.set_source_rgb(*rgb(style["fill"]));ctx.fill_preserve()
        if style["stroke_width"]>0:
            ctx.set_source_rgb(*rgb(style["stroke"]));ctx.set_line_width(style["stroke_width"])
            ctx.stroke()
        else:
            ctx.new_path()
    surface.flush()
    require(surface.get_stride()==width*4,"CAIRO_STRIDE")
    return bytes(surface.get_data())


def render(raw, backend, path, ffmpeg, ffprobe, *, resolution='preview'):
    job,scene=admit(raw)
    require(backend in VERSIONS,"VECTOR_BACKEND")
    package,expected=VERSIONS[backend]
    require(version(package)==expected,"VECTOR_VERSION_MISMATCH")
    path=Path(path)
    require(path.parent.is_dir() and not path.exists() and not path.is_symlink(),"VECTOR_NEW_OUTPUT")
    require(resolution in ("preview","final") and (resolution=="preview" or backend=="cairo"),"VECTOR_RESOLUTION")
    width,height=(1080,1920) if resolution=="final" else (WIDTH,HEIGHT)
    pixfmt,draw=("rgb24",pillow_frame) if backend=="pillow" else ("bgr0",lambda s,i:cairo_frame(s,i,width,height))
    cmd=[ffmpeg,"-v","error","-nostdin","-n","-f","rawvideo","-pixel_format",pixfmt,
         "-video_size",f"{width}x{height}","-framerate","30","-i","pipe:0",
         "-an","-c:v","libx264","-preset","veryfast","-crf","18","-threads","2",
         "-vf","setsar=1","-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for i in range(job.total_frames):
            p.stdin.write(draw(scene,i))
        p.stdin.close()
        require(p.wait(timeout=15)==0,"VECTOR_ENCODER_FAILED")
    finally:
        if p.poll() is None:
            p.kill();p.wait()
    video_grid(path,width=width,height=height,count=job.total_frames,ffprobe=ffprobe)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job",type=Path);p.add_argument("backend",choices=sorted(VERSIONS))
    p.add_argument("out",type=Path);p.add_argument("--ffmpeg",required=True);p.add_argument("--ffprobe",required=True)
    p.add_argument("--resolution",choices=("preview","final"),default="preview")
    a=p.parse_args()
    with a.job.open("rb") as f:raw=f.read(2_000_001)
    render(raw,a.backend,a.out,a.ffmpeg,a.ffprobe,resolution=a.resolution)


if __name__=="__main__":
    main()
