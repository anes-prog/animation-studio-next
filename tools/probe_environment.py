"""R01.02 inventory and media checks; no dependency installs or network here."""
import argparse
import hashlib
import importlib.metadata as md
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tomllib

def command(*args):
    return subprocess.run(args, check=True, capture_output=True,
                          timeout=45).stdout

def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def write(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True)+"\n", encoding="utf-8")

def preflight(out, minimum):
    free = shutil.disk_usage(Path(out).resolve().parent).free
    report = {"python": sys.version, "platform": platform.system(),
              "arch": platform.machine(), "cpus": os.cpu_count(),
              "free_disk_bytes": free, "min_free_disk_bytes": minimum}
    write(out, report)
    if sys.version_info[:2] != (3,12) or platform.system() != "Linux":
        raise ValueError("Only Linux CPython 3.12 first target")
    if platform.machine() not in ("x86_64", "AMD64") or free < minimum:
        raise ValueError("Unsupported architecture or insufficient free disk")

def inventory(out, lock):
    import manim
    import numpy
    import cairo
    import manimpango
    import av
    if md.version("manim") != "0.22.1" or md.version("numpy") != "2.4.2":
        raise ValueError("Direct pin mismatch")
    lockdata = tomllib.loads(Path(lock).read_text(encoding="utf-8"))
    if not lockdata.get("package"):
        raise ValueError("Lock empty")
    # Registry packages must have a recorded artifact hash. The project itself
    # is local. Source-build requirements and native system packages are separate.
    for item in lockdata["package"]:
        if "registry" in item.get("source", {}):
            records = item.get("wheels", []) + ([item["sdist"]] if "sdist" in item else [])
            if not records or any(not str(x.get("hash","")).startswith("sha256:") for x in records):
                raise ValueError("Unhashed distribution: "+item["name"])
    packages = []
    for dist in md.distributions():
        m = dist.metadata
        notices = []
        for f in dist.files or ():
            if any(x in str(f).lower() for x in ("license", "copying", "notice")):
                p = Path(dist.locate_file(f))
                if p.is_file() and p.stat().st_size <= 2_000_000:
                    notices.append({"file":str(f), "sha256":sha(p)})
        packages.append({"name":m["Name"], "version":dist.version,
                         "license_expression":m.get("License-Expression"),
                         "license":(m.get("License") or "")[:2000],
                         "license_classifiers":[x for x in m.get_all("Classifier",[]) if x.startswith("License")],
                         "notice_files":notices})
    font = command("fc-match","-f","%{file}","DejaVu Sans").decode().strip()
    if not font or not Path(font).is_file():
        raise ValueError("Missing font")
    tools = {}
    for tool in ("ffmpeg","ffprobe"):
        path = shutil.which(tool)
        if not path:
            raise ValueError("Missing "+tool)
        tools[tool] = {"version":command(tool,"-version").decode().splitlines()[0],
                       "sha256":sha(path)}
    write(out, {"python":sys.version,"lock_sha256":sha(lock),
                "imports":["manim","numpy","cairo","manimpango","av"],
                "cairo_version":cairo.cairo_version_string(),
                "native_pkg_config":{p:command("pkg-config","--modversion",p).decode().strip()
                                     for p in ("cairo","pango","pangocairo")},
                "font":{"family":"DejaVu Sans","sha256":sha(font)},
                "tools":tools,"packages":sorted(packages,key=lambda p:p["name"].lower()),
                "license_review":"PENDING_HUMAN_REVIEW"})

def check_motion(raw, width=135, height=240):
    frame_bytes = width*height*3
    if len(raw) != frame_bytes*2:
        raise ValueError("Expected two sampled RGB frames")
    centers = []
    for i in range(2):
        buf = raw[i*frame_bytes:(i+1)*frame_bytes]
        xs = []
        for p in range(width*height):
            r,g,b = buf[3*p:3*p+3]
            if r < 85 and g > 145 and b > 145:
                xs.append(p%width)
        if len(xs) < 40:
            raise ValueError("Expected cyan motion target not found")
        centers.append(sum(xs)/len(xs))
    if centers[1]-centers[0] < width*0.4:
        raise ValueError("Insufficient intended horizontal motion")
    return centers

def validate_normalization_input(streams):
    if len(streams) != 1 or streams[0].get("codec_type") != "video":
        raise ValueError("Expected one silent Manim video stream")
    s = streams[0]
    expected = {"width":540, "height":960, "codec_name":"h264",
                "pix_fmt":"yuv420p", "r_frame_rate":"30/1",
                "avg_frame_rate":"30/1", "nb_read_frames":"60"}
    for key, value in expected.items():
        if s.get(key) != value:
            raise ValueError(f"Invalid raw Manim segment: {key}={s.get(key)!r}")
    if s.get("sample_aspect_ratio") not in (None, "N/A", "0:1", "1:1"):
        raise ValueError("Unexpected non-square raw pixel aspect")
    if abs(float(s["duration"])-2)>0.001:
        raise ValueError("Invalid raw Manim duration")
    return s

def pixel_hash(video):
    # Hash decoded YUV420P bytes, not container or timestamps.
    result = command("ffmpeg","-v","error","-xerror","-i",str(video),
                     "-map","0:v:0","-pix_fmt","yuv420p",
                     "-c:v","rawvideo","-f","hash","-hash","sha256","-")
    value = result.decode().strip()
    if not value.startswith("SHA256=") or len(value)!=71:
        raise ValueError("Unexpected decoded pixel hash")
    return value[7:]

def normalize(raw, video, out):
    raw, video = Path(raw), Path(video)
    if raw.resolve() == video.resolve() or video.exists():
        raise ValueError("Refuse to overwrite raw or existing output")
    raw_streams = json.loads(command("ffprobe","-v","error","-count_frames",
                                 "-show_streams","-of","json",str(raw)))["streams"]
    source = validate_normalization_input(raw_streams)
    before = pixel_hash(raw)
    # H.264 VUI SAR + container DAR, no frame re-encoding.
    temp = video.with_name(video.stem+".normalizing.mp4")
    if temp.exists():
        raise ValueError("Unexpected existing temporary output")
    try:
        command("ffmpeg","-v","error","-xerror","-n","-i",str(raw),"-map","0:v:0",
                "-c:v","copy","-bsf:v","h264_metadata=sample_aspect_ratio=1/1",
                "-aspect","9:16","-movflags","+faststart",str(temp))
        after = pixel_hash(temp)
        if before != after:
            raise ValueError("Decoded pixels changed during metadata normalization")
        normalized = json.loads(command("ffprobe","-v","error","-show_streams",
                                      "-of","json",str(temp)))["streams"][0]
        if normalized.get("sample_aspect_ratio")!="1:1" or normalized.get("display_aspect_ratio")!="9:16":
            raise ValueError("Explicit square-pixel aspect missing after normalization")
        temp.replace(video)
        write(out,{"raw_sha256":sha(raw),"normalized_sha256":sha(video),
                   "raw_sar":source.get("sample_aspect_ratio"),
                   "normalized_sar":"1:1","normalized_dar":"9:16",
                   "decoded_pixel_sha256":before,"pixel_identity":"PASS",
                   "method":"H264 bitstream metadata + container aspect; stream copy"})
    finally:
        if temp.exists():
            temp.unlink()

def verify(video, out):
    v = json.loads(command("ffprobe","-v","error","-count_frames",
        "-show_streams","-show_format","-of","json",str(video)))
    streams = v["streams"]
    if len(streams)!=1 or streams[0]["codec_type"]!="video":
        raise ValueError("Expected silent video only")
    s = streams[0]
    expected = {"width":540,"height":960,"codec_name":"h264","pix_fmt":"yuv420p",
                "r_frame_rate":"30/1","avg_frame_rate":"30/1","sample_aspect_ratio":"1:1",
                "nb_read_frames":"60"}
    for k, val in expected.items():
        if s.get(k)!=val:
            raise ValueError(f"{k}: expected {val!r}, got {s.get(k)!r}")
    if abs(float(s["duration"])-2)>0.001:
        raise ValueError("Duration mismatch")
    frames = json.loads(command("ffprobe","-v","error","-select_streams","v:0",
                  "-show_frames","-show_entries","frame=best_effort_timestamp",
                  "-of","json",str(video)))["frames"]
    from fractions import Fraction
    pts = [int(f["best_effort_timestamp"]) for f in frames]
    if len(pts)!=60 or pts[0]!=0 or any((b-a)*Fraction(s["time_base"]) != Fraction(1,30)
                                      for a,b in zip(pts,pts[1:])):
        raise ValueError("Incorrect CFR presentation timestamps")
    command("ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-")
    raw = command("ffmpeg","-v","error","-i",str(video),"-vf",
        "select=eq(n\\,0)+eq(n\\,59),scale=135:240","-fps_mode","passthrough",
        "-f","rawvideo","-pix_fmt","rgb24","-")
    centers = check_motion(raw)
    write(out, {"scope":"R01.02_REAL_SYNTHETIC_MANIM_PROBE","format":expected,
                "duration_sec":2,"full_decode":"PASS","cfr_pts":"PASS",
                "cyan_centroid_x_135px":centers,"motion":"PASS",
                "video_sha256":sha(video),"video_bytes":Path(video).stat().st_size,
                "license_review":"PENDING","windows":"NOT_RUN",
                "production_profile_approved":False})

def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd",required=True)
    q = sub.add_parser("preflight");q.add_argument("--out",required=True);q.add_argument("--minimum",type=int,default=4294967296)
    q = sub.add_parser("inventory");q.add_argument("--out",required=True);q.add_argument("--lock",required=True)
    q = sub.add_parser("verify");q.add_argument("--out",required=True);q.add_argument("--video",required=True)
    q = sub.add_parser("normalize");q.add_argument("--raw",required=True);q.add_argument("--video",required=True);q.add_argument("--out",required=True)
    a = p.parse_args()
    if a.cmd == "preflight": preflight(a.out,a.minimum)
    elif a.cmd == "inventory": inventory(a.out,a.lock)
    elif a.cmd == "normalize": normalize(a.raw,a.video,a.out)
    else: verify(a.video,a.out)

if __name__ == "__main__":
    main()
