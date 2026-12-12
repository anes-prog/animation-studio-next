"""Verify actual encoded media: decoded counts, CFR, AAC grid and loudness."""
import hashlib
import json
import math
import re
from fractions import Fraction
from .probe import local_file, require, run, video_grid, stream_duration, probe, MediaError


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def loudness(path, ffmpeg="ffmpeg", *, prefix=""):
    path = local_file(path)
    af = (prefix + "," if prefix else "") + "loudnorm=I=-16:TP=-2:LRA=11:print_format=json"
    p = run([ffmpeg, "-hide_banner", "-nostats", "-nostdin", "-threads", "2",
             "-protocol_whitelist", "file,pipe", "-i", path, "-map", "0:a:0",
             "-af", af, "-f", "null", "-"], timeout=90)
    found = re.search(rb'\{\s*"input_i"\s*:.*?\}', p.stderr, re.S)
    require(found is not None, "LOUDNESS_MISSING")
    try:
        report = json.loads(found.group())
        values = {key: float(report[key]) for key in
                  ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    except (ValueError, KeyError, TypeError) as exc:
        raise MediaError("LOUDNESS_INVALID") from exc
    require(all(math.isfinite(v) for v in values.values()), "LOUDNESS_NONFINITE")
    return values


def full_decode(path, ffmpeg="ffmpeg", *, audio=False):
    cmd = [ffmpeg, "-v", "error", "-xerror", "-nostdin", "-threads", "2",
           "-protocol_whitelist", "file,pipe", "-i", local_file(path), "-map", "0:v:0"]
    if audio:
        cmd += ["-map", "0:a:0"]
    run([*cmd, "-f", "null", "-"])


def verify_final(path, *, width, height, count, ffmpeg="ffmpeg", ffprobe="ffprobe"):
    streams = video_grid(path, width=width, height=height, count=count, ffprobe=ffprobe, audio=True)
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    require(len(audio) == 1, "AUDIO_STREAM_COUNT")
    a = audio[0]
    require(a.get("codec_name") == "aac" and a.get("sample_rate") == "48000"
            and a.get("channels") == 1, "AAC_FORMAT")
    require(stream_duration(a) == Fraction(count, 30), "AUDIO_STREAM_DURATION")
    require(a.get("start_pts") == 0, "AUDIO_START")
    frames = probe(path, ffprobe, frames=True, selector="a:0").get("frames", [])
    cursor = 0
    try:
        base = Fraction(a["time_base"])
        for frame in frames:
            require(Fraction(int(frame["best_effort_timestamp"])) * base == Fraction(cursor, 48000),
                    "AUDIO_PTS_GAP")
            n = int(frame["nb_samples"])
            require(0 < n <= 1024, "AAC_SAMPLE_BLOCK")
            cursor += n
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, MediaError):
            raise
        raise MediaError("AUDIO_PTS_UNKNOWN") from exc
    require(count * 1600 <= cursor <= count * 1600 + 1023, "AAC_DECODED_SAMPLE_COUNT")
    full_decode(path, ffmpeg, audio=True)
    levels = loudness(path, ffmpeg)
    require(-17 <= levels["input_i"] <= -15 and levels["input_tp"] <= -1, "AAC_LOUDNESS_GATE")
    return {"sha256": sha256_file(path), "width": width, "height": height, "frame_count": count,
            "duration_seconds": count / 30, "intended_samples": count * 1600,
            "decoded_samples": cursor, "audio_lufs": levels["input_i"], "audio_dbtp": levels["input_tp"],
            "full_decode": "PASS", "cfr_pts": "PASS", "audio_pts": "PASS",
            "human_playback": "NOT_RUN", "production_approved": False}
