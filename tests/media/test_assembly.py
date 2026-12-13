"""N06.01 real FFmpeg integration: generated fixtures, no provider or renderer."""
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave

from animation_studio.media.ffmpeg import Segment, assemble
from animation_studio.media.probe import MediaError, video_grid
from animation_studio.media.verify import verify_final, sha256_file

FF = shutil.which("ffmpeg")
FP = shutil.which("ffprobe")


def clip(path, color="red", size="540x960", fps=30, frames=30, sar="1/1"):
    subprocess.run([FF,"-v","error","-nostdin","-y","-f","lavfi","-i",
                    f"color=c={color}:s={size}:r={fps}","-frames:v",str(frames),
                    "-vf",f"setsar={sar}","-c:v","libx264","-threads","2","-pix_fmt","yuv420p",str(path)],
                   check=True,timeout=30)


def audio(path,samples):
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000)
        w.writeframes(b"".join(struct.pack("<h",int(6000*math.sin(2*math.pi*440*i/48000)))
                               for i in range(samples)))


@unittest.skipUnless(FF and FP,"requires local FFmpeg and ffprobe")
class AssemblyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix="media fixtures ")
        cls.root=Path(cls.temp.name)
        cls.a=cls.root/"red.mp4";cls.b=cls.root/"blue.mp4";cls.wav=cls.root/"audio.wav"
        clip(cls.a);clip(cls.b,"blue");audio(cls.wav,96000-321)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def assemble(self,segments=None,wav=None,name="assembled.mp4",pad=321):
        return assemble(segments or [Segment(self.a,30),Segment(self.b,30)],wav or self.wav,
                        self.root/name,width=540,height=960,final_pad_samples=pad,ffmpeg=FF,ffprobe=FP)

    def test_real_two_segment_output_and_order(self):
        report=self.assemble()
        path=self.root/"assembled.mp4"
        self.assertEqual(report["frame_count"],60)
        self.assertEqual(report["intended_samples"],96000)
        self.assertEqual(report["sha256"],sha256_file(path))
        self.assertEqual(report["segment_frames"],[30,30])
        self.assertEqual(report["full_decode"],"PASS")
        self.assertEqual(report["cfr_pts"],"PASS")
        self.assertFalse(report["production_approved"])
        for time,channel in (("0.4",0),("1.4",2)):
            pixel=subprocess.check_output([FF,"-v","error","-ss",time,"-i",str(path),"-frames:v","1",
                                            "-vf","scale=1:1","-pix_fmt","rgb24","-f","rawvideo","-"])
            self.assertEqual(len(pixel),3)
            self.assertGreater(pixel[channel],180)
            self.assertLess(pixel[2-channel],50)
        self.assertEqual(verify_final(path,width=540,height=960,count=60,ffmpeg=FF,ffprobe=FP)["sha256"],
                         report["sha256"])
        # Optional evidence export is confined to a caller-owned CI directory.
        if os.environ.get("MEDIA_EVIDENCE_DIR"):
            import json
            target=Path(os.environ["MEDIA_EVIDENCE_DIR"]);target.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,target/"assembled.mp4")
            (target/"report.json").write_text(json.dumps(report,indent=2)+"\n")

    def test_short_segment_and_short_audio_rejected(self):
        with self.assertRaisesRegex(MediaError,"VIDEO_DURATION"):
            self.assemble([Segment(self.a,29),Segment(self.b,31)],name="short.mp4")
        self.assertFalse((self.root/"short.mp4").exists())
        with self.assertRaisesRegex(MediaError,"WAV_DURATION"):
            self.assemble(name="wrong-audio.mp4",pad=0)

    def test_corrupt_input_rejected(self):
        bad=self.root/"broken.mp4";bad.write_bytes(b"not a video")
        with self.assertRaises(MediaError):
            self.assemble([Segment(bad,30),Segment(self.b,30)],name="broken-out.mp4")
        self.assertFalse((self.root/"broken-out.mp4").exists())

    def test_geometry_sar_and_fps_rejected(self):
        for name,kw,code in (("size",{"size":"270x480"},"GEOMETRY_MISMATCH"),
                             ("sar",{"sar":"2/1"},"SAR_MISMATCH"),
                             ("fps",{"fps":25},"FPS_MISMATCH")):
            path=self.root/f"{name}.mp4";clip(path,**kw)
            with self.subTest(name=name), self.assertRaisesRegex(MediaError,code):
                video_grid(path,width=540,height=960,count=30,ffprobe=FP)

    def test_existing_output_never_overwritten(self):
        path=self.root/"existing.mp4";path.write_bytes(b"keep")
        with self.assertRaisesRegex(MediaError,"OUTPUT_MUST_BE_NEW"):
            self.assemble(name=path.name)
        self.assertEqual(path.read_bytes(),b"keep")

    def test_invalid_padding_rejected(self):
        with self.assertRaisesRegex(MediaError,"PAD_BUDGET"):
            self.assemble(name="pad.mp4",pad=1600)


if __name__=="__main__":
    unittest.main()
