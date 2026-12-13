"""Strict synthetic/development assembler with explicit trusted argv."""
from dataclasses import dataclass
from pathlib import Path
import os
import tempfile
import wave
from .probe import local_file, require, run, video_grid, MediaError, MAX_FRAMES
from .verify import full_decode, loudness, verify_final, sha256_file

MAX_SEGMENTS = 24


@dataclass(frozen=True)
class Segment:
    path: Path
    frames: int


def validate_wav(path, expected_samples, pad):
    try:
        with wave.open(str(path), "rb") as wav:
            require((wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype())
                    == (1, 2, 48000, "NONE"), "WAV_FORMAT")
            require(wav.getnframes() + pad == expected_samples, "WAV_DURATION")
            actual = 0
            while chunk := wav.readframes(8192):
                actual += len(chunk)
            require(actual == 2 * (expected_samples - pad), "WAV_TRUNCATED")
    except (wave.Error, EOFError, OSError) as exc:
        raise MediaError("INVALID_WAV") from exc


def assemble(segments, wav, output, *, width, height, final_pad_samples=0,
             ffmpeg="ffmpeg", ffprobe="ffprobe"):
    """Accept only already compatible segments; normalize explicitly, never hide mismatch.
    Caller supplies trusted local files and approved execution budget. No public/private
    production admission, no arbitrary filter expressions or model-supplied argv.
    """
    require(isinstance(segments, (tuple, list)) and 1 <= len(segments) <= MAX_SEGMENTS, "SEGMENT_BUDGET")
    require(all(isinstance(s, Segment) and type(s.frames) is int and s.frames > 0 for s in segments),
            "INVALID_SEGMENT")
    count = sum(s.frames for s in segments)
    require(1 <= count <= MAX_FRAMES, "FRAME_BUDGET")
    require(type(final_pad_samples) is int and 0 <= final_pad_samples < 1600, "PAD_BUDGET")
    output = Path(output)
    require(output.suffix.lower() == ".mp4" and output.parent.is_dir()
            and not output.exists() and not output.is_symlink(), "OUTPUT_MUST_BE_NEW")
    wav = local_file(wav)
    samples = count * 1600
    validate_wav(wav, samples, final_pad_samples)
    paths = [local_file(s.path) for s in segments]
    source_hashes = [sha256_file(p) for p in paths] + [sha256_file(wav)]
    for path, s in zip(paths, segments):
        video_grid(path, width=width, height=height, count=s.frames, ffprobe=ffprobe)
        full_decode(path, ffmpeg)
    prefix = (f"apad=pad_len={final_pad_samples}," if final_pad_samples else "") + f"atrim=end_sample={samples}"
    levels = loudness(wav, ffmpeg, prefix=prefix)
    keys = {"measured_I": "input_i", "measured_TP": "input_tp", "measured_LRA": "input_lra",
            "measured_thresh": "input_thresh", "offset": "target_offset"}
    af = (prefix + ",loudnorm=I=-16:TP=-2:LRA=11:linear=false:" +
          ":".join(f"{k}={levels[v]}" for k, v in keys.items()) +
          f",aresample=48000,atrim=end_sample={samples},asetpts=N/SR/TB")
    # All inputs checked before this filter. Rebase each segment, normalize
    # the identical geometry/SAR/pixel format and preserve integer CFR grid.
    filters = [f"[{i}:v]scale={width}:{height},setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS[v{i}]"
               for i in range(len(paths))]
    filters.append("".join(f"[v{i}]" for i in range(len(paths))) +
                   f"concat=n={len(paths)}:v=1:a=0,settb=1/30,setpts=N[outv]")
    filters.append(f"[{len(paths)}:a]{af}[outa]")
    with tempfile.TemporaryDirectory(prefix=".assembly-", dir=output.parent) as tmp:
        candidate = Path(tmp) / "verified.mp4"
        cmd = [ffmpeg, "-v", "error", "-nostdin", "-n", "-filter_complex_threads", "2"]
        for path in [*paths, wav]:
            cmd += ["-threads", "2", "-protocol_whitelist", "file,pipe", "-i", path]
        cmd += ["-filter_complex", ";".join(filters), "-map", "[outv]", "-map", "[outa]",
                "-r", "30", "-fps_mode", "cfr", "-c:v", "libx264", "-preset", "fast", "-threads", "2", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "1",
                "-movie_timescale", "48000", "-movflags", "+faststart", candidate]
        run(cmd, timeout=180)
        audio_recovery = False
        try:
            report = verify_final(candidate, width=width, height=height, count=count, ffmpeg=ffmpeg, ffprobe=ffprobe)
        except MediaError as exc:
            if str(exc) != "AAC_LOUDNESS_GATE":
                raise
            # One bounded audio-only recovery. Preserve encoded video frames.
            # Compress peaks before normalization; leave headroom for AAC.
            recovered = Path(tmp) / "audio-recovered.mp4"
            recovery_filter = (prefix + ",acompressor=threshold=0.045:ratio=3:attack=5:release=100:makeup=1,"
                "loudnorm=I=-16:TP=-3:LRA=11,aresample=48000,"
                f"atrim=end_sample={samples},asetpts=N/SR/TB")
            run([ffmpeg, "-v", "error", "-nostdin", "-n", "-threads", "2",
                 "-protocol_whitelist", "file,pipe", "-i", candidate,
                 "-protocol_whitelist", "file,pipe", "-i", wav,
                 "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                 "-af", recovery_filter, "-c:a", "aac", "-b:a", "192k",
                 "-ar", "48000", "-ac", "1", "-movie_timescale", "48000",
                 "-movflags", "+faststart", recovered], timeout=180)
            report = verify_final(recovered, width=width, height=height, count=count, ffmpeg=ffmpeg, ffprobe=ffprobe)
            candidate = recovered
            audio_recovery = True
        report["audio_only_recovery"] = audio_recovery
        require(source_hashes == [sha256_file(p) for p in paths] + [sha256_file(wav)], "INPUT_CHANGED")
        # Atomic create-only publication of a verified local artifact, not upload.
        try:
            os.link(candidate, output)
        except OSError as exc:
            raise MediaError("OUTPUT_CREATE_FAILED") from exc
    report.update(segment_frames=[s.frames for s in segments], input_sha256=source_hashes,
                  final_pad_samples=final_pad_samples, source_loudness=levels)
    return report
