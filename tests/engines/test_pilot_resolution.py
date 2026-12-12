"""Full-size mode is an explicit local development choice, not job-controlled."""
import unittest
from animation_studio.engines.manim_ce.worker import dimensions

class ResolutionTests(unittest.TestCase):
    def test_fixed_9_16_modes(self):
        self.assertEqual(dimensions("preview"),(540,960))
        self.assertEqual(dimensions("final"),(1080,1920))
        for mode in ("preview","final"):
            w,h=dimensions(mode)
            self.assertEqual(w*16,h*9)
    def test_arbitrary_size_rejected(self):
        for mode in ("4k",None,"1080x1920"):
            with self.assertRaises(ValueError):
                dimensions(mode)


class PilotLayoutGateTests(unittest.TestCase):
    def test_original_safe_area_and_old_failure(self):
        import importlib.util
        from pathlib import Path
        path=Path(__file__).resolve().parents[2]/"examples/pilots/sine_cycle.py"
        spec=importlib.util.spec_from_file_location("sine_pilot_fixture",path)
        module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.SAFE_AREA,(40,90,450,775))
        self.assertTrue(module.within_safe_area((40,90,450,775)))
        self.assertFalse(module.within_safe_area((55,84,457,795)))
        for bad in ((39,90,450,775),(40,89,450,775),(40,90,451,775),(40,90,450,776)):
            self.assertFalse(module.within_safe_area(bad))
