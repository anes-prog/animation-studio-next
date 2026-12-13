import hashlib
from pathlib import Path
import tempfile
import unittest
import shutil
import subprocess

from animation_studio.quality.inspect import (
    WIDTH, HEIGHT, Expectation, inspect_samples, sample_indices, contact_sheet, decode_samples)
from animation_studio.runtime.dag import scene_dag, repair_plan
from animation_studio.runtime.store import RunStore


def marker(x,y,size=10):
    data=bytearray(WIDTH*HEIGHT*3)
    for row in range(y,y+size):
        start=(row*WIDTH+x)*3
        data[start:start+size*3]=bytes((250,30,30))*size
    return bytes(data)


def oracle(kind="translate"):
    return Expectation("ball",(250,30,30),(20,20,250,450),0,9,kind,80,120,8)


class QualityTests(unittest.TestCase):
    def test_visible_motion_and_hold(self):
        e=oracle()
        moving={0:marker(30,40),4:marker(80,40),8:marker(130,40)}
        r=inspect_samples("scene_a",moving,[e],9)
        self.assertEqual(r["status"],"NO_SAMPLED_ISSUES")
        self.assertFalse(r["editorial_approved"])
        self.assertGreater(r["observations"][0]["excursion_px"],90)
        still={i:marker(30,40) for i in sample_indices([e],9)}
        self.assertEqual(inspect_samples("scene_a",still,[oracle("hold")],9)["issues"],[])
        self.assertIn("EXPECTED_MOTION_ABSENT",{x["code"] for x in inspect_samples("scene_a",still,[e],9)["issues"]})
        self.assertTrue(contact_sheet(moving,[0,4,8]).startswith(b"P6\n810 480\n255\n"))

    def test_missing_and_overflow(self):
        r=inspect_samples("scene_a",{0:marker(30,40),4:marker(1,40),8:bytes(WIDTH*HEIGHT*3)},[oracle()],9)
        self.assertEqual({x["code"] for x in r["issues"]},{"MARKER_MISSING_OR_OCCLUDED","MARKER_OUTSIDE_SAFE_BOX"})
        plan=repair_plan([r,{"scene_id":"scene_b","status":"NO_SAMPLED_ISSUES","issues":[]},
                          {"scene_id":"scene_c","status":"NOT_RUN"}])
        self.assertEqual(plan["affected_scenes"],["scene_a"])
        self.assertEqual(plan["unknown_scenes"],["scene_c"])
        self.assertFalse(plan["auto_rerender"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"local FFmpeg required")
    def test_real_decoded_fixture(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"marker.mp4"
            frames=b"".join(marker(30+10*i,40) for i in range(9))
            subprocess.run(["ffmpeg","-v","error","-nostdin","-f","rawvideo","-pixel_format","rgb24",
                            "-video_size","270x480","-framerate","30","-i","pipe:0","-vf","scale=540:960:flags=neighbor,setsar=1",
                            "-c:v","libx264","-threads","2","-pix_fmt","yuv420p",str(p)],
                           input=frames,check=True,timeout=30)
            e=oracle()
            actual=decode_samples(p,width=540,height=960,count=9,indices=sample_indices([e],9))
            self.assertEqual(inspect_samples("scene_a",actual,[e],9)["status"],"NO_SAMPLED_ISSUES")

    def test_repair_preserves_unaffected_checkpoint(self):
        h=lambda s:hashlib.sha256(s.encode()).hexdigest()
        kwargs=dict(audio_hash=h("audio"),assembly_settings_hash=h("assembly"),quality_settings_hash=h("quality"))
        with tempfile.TemporaryDirectory() as d:
            with RunStore(d,"repair",create=True) as store:
                old=scene_dag([("a",h("a")),("b",h("b"))],**kwargs)
                store.reconcile(old)
                for n in ("render-a","quality-a","render-b","quality-b","assemble","review"):
                    store.start(n);store.commit(n,{"artifact":n.encode()})
                previous=store.snapshot()["nodes"]["render-b"]
                result=store.reconcile(scene_dag([("a",h("a changed")),("b",h("b"))],**kwargs))
                self.assertEqual(set(result["reused"]),{"render-b","quality-b"})
                self.assertEqual(set(result["invalidated"]),{"render-a","quality-a","assemble","review"})
                self.assertEqual(store.snapshot()["nodes"]["render-b"],previous)
                self.assertEqual(store.output_path("render-b","artifact").read_bytes(),b"render-b")
                self.assertEqual(store.verify()["succeeded"],2)

    def test_scene_order_changes_only_assembly_descendants(self):
        h=lambda s:hashlib.sha256(s.encode()).hexdigest()
        kw=dict(audio_hash=h("audio"),assembly_settings_hash=h("assembly"),quality_settings_hash=h("quality"))
        a={x.id:x.input_sha256 for x in scene_dag([("a",h("a")),("b",h("b"))],**kw)}
        b={x.id:x.input_sha256 for x in scene_dag([("b",h("b")),("a",h("a"))],**kw)}
        self.assertNotEqual(a["assemble"],b["assemble"])
        self.assertEqual(a["render-a"],b["render-a"])
        self.assertEqual(a["render-b"],b["render-b"])


if __name__=="__main__":
    unittest.main()
