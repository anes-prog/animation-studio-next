import importlib.util
import json
from pathlib import Path
import unittest
from animation_studio.engines.vector_compare import admit,shape,pixel
from animation_studio.engines.manim_ce.compiler import sample
from animation_studio.media.probe import MediaError

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location("vector_fixture",ROOT/"examples/pilots/vector/compare.py")
fixture=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(fixture)
REV="a"*40

class VectorTests(unittest.TestCase):
    def test_same_valid_generic_scene(self):
        job,scene=admit(fixture.fixture(REV))
        self.assertEqual(job.total_frames,480)
        marker=next(o for o in scene["objects"] if o["id"]=="marker")
        a=shape(marker,sample(scene,0)["marker"])
        b=shape(marker,sample(scene,240)["marker"])
        self.assertEqual(a[0],"circle")
        self.assertAlmostEqual(a[1][0],126)
        self.assertAlmostEqual(b[1][0],252)
        self.assertAlmostEqual(a[1][2],16.2)

    def test_unsupported_scale_opacity_and_rotation(self):
        for key,val in (("scale",2),("opacity",.5),("rotation_rad",.2)):
            d=json.loads(fixture.fixture(REV))
            d["scenes"][0]["objects"][1][key]=val
            with self.subTest(key=key),self.assertRaises(MediaError):
                admit(json.dumps(d).encode())

    def test_coordinate_mapping(self):
        self.assertEqual(pixel([0,0]),(270,480))
        self.assertEqual(pixel([-4.5,8]),(0,0))

if __name__=="__main__":unittest.main()
