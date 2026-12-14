import unittest
from animation_studio.engines.duration import valid_scene_frames,scene_frame_bounds

class DurationPolicyTests(unittest.TestCase):
    def test_common_bounds(self):
        for engine in ("manim_ce","pycairo","physics_scipy","vtk_3d"):
            self.assertEqual(scene_frame_bounds(engine=engine),(450,600))
            for n in (450,600):self.assertTrue(valid_scene_frames(n,engine=engine))
            for n in (449,601,True):self.assertFalse(valid_scene_frames(n,engine=engine))
    def test_extended_only_manim(self):
        self.assertTrue(valid_scene_frames(620,"pilot_math_2d_extended_v1"))
        for engine in ("vtk_3d","physics_scipy","pycairo"):
            with self.assertRaises(ValueError):scene_frame_bounds("pilot_math_2d_extended_v1",engine=engine)
    def test_vtk_probe_separate(self):
        self.assertTrue(valid_scene_frames(60,engine="vtk_3d",probe=True))
        self.assertFalse(valid_scene_frames(60,engine="vtk_3d"))
        self.assertFalse(valid_scene_frames(450,engine="vtk_3d",probe=True))
