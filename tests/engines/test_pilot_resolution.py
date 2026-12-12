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
