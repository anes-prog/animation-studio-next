"""Strict ffprobe measurements, independent of renderer reports."""
from fractions import Fraction
from pathlib import Path
import json
import subprocess

MAX_FRAMES = 2400
MAX_BYTES = 512 * 1024 * 1024


class MediaError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise MediaError(code)


def local_file(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "INVALID_LOCAL_INPUT")
    require(0 < path.stat().st_size <= MAX_BYTES, "INPUT_SIZE")
    return path.resolve()


def run(argv, *, timeout=90):
    try:
        p = subprocess.run(list(map(str, argv)), shell=False, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                           check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MediaError("MEDIA_PROCESS_ERROR") from exc
    require(p.returncode == 0, "MEDIA_PROCESS_FAILED")
    return p


def probe(path, ffprobe="ffprobe", *, frames=False, selector=None):
    path = local_file(path)
    cmd = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
           "-show_streams", "-show_format"]
    if selector:
        cmd += ["-select_streams", selector]
    if frames:
        cmd += ["-show_frames", "-show_entries", "frame=best_effort_timestamp,nb_samples,media_type"]
    # Frame-only query does not need stream metadata; use separate calls.
    if frames:
        cmd = [ffprobe, "-v", "error", "-protocol_whitelist", "file,pipe",
               "-select_streams", selector or "v:0", "-show_frames",
               "-show_entries", "frame=best_effort_timestamp,nb_samples,media_type"]
    try:
        return json.loads(run([*cmd, "-of", "json", path]).stdout)
    except (ValueError, KeyError, TypeError) as exc:
        raise MediaError("INVALID_PROBE") from exc


def stream_duration(stream):
    try:
        return Fraction(stream["time_base"]) * int(stream["duration_ts"])
    except (KeyError, ValueError, ZeroDivisionError, TypeError) as exc:
        raise MediaError("STREAM_DURATION_UNKNOWN") from exc


def video_grid(path, *, width, height, count, ffprobe="ffprobe", audio=False):
    require(type(count) is int and 1 <= count <= MAX_FRAMES, "FRAME_BUDGET")
    require((width, height) in {(540, 960), (1080, 1920)}, "GEOMETRY_BUDGET")
    data = probe(path, ffprobe)
    streams = data.get("streams", [])
    require(len(streams) == (2 if audio else 1), "STREAM_COUNT")
    videos = [s for s in streams if s.get("codec_type") == "video"]
    require(len(videos) == 1, "VIDEO_STREAM_COUNT")
    v = videos[0]
    require((v.get("width"), v.get("height")) == (width, height), "GEOMETRY_MISMATCH")
    require(v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", "VIDEO_FORMAT")
    require(v.get("sample_aspect_ratio") == "1:1", "SAR_MISMATCH")
    require(v.get("avg_frame_rate") == "30/1" and v.get("r_frame_rate") == "30/1", "FPS_MISMATCH")
    require(stream_duration(v) == Fraction(count, 30), "VIDEO_DURATION")
    try:
        require(int(v["start_pts"]) == 0, "VIDEO_START")
        timebase = Fraction(v["time_base"])
        decoded = probe(path, ffprobe, frames=True)["frames"]
        require(len(decoded) == count, "DECODED_FRAME_COUNT")
        require(all(Fraction(int(frame["best_effort_timestamp"])) * timebase == Fraction(i, 30)
                    for i, frame in enumerate(decoded)), "CFR_PTS_MISMATCH")
    except (KeyError, ValueError, TypeError, ZeroDivisionError) as exc:
        if isinstance(exc, MediaError):
            raise
        raise MediaError("VIDEO_PTS_UNKNOWN") from exc
    return streams
