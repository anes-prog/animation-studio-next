import unittest
from animation_studio.quality.composition import analyze_frame,analyze_samples,BACKGROUND
from animation_studio.quality.inspect import WIDTH,HEIGHT

def frame(rectangles=()):
    buf=bytearray(bytes(BACKGROUND)*(WIDTH*HEIGHT))
    for x,y,w,h in rectangles:
        for row in range(y,y+h):
            a=(row*WIDTH+x)*3
            buf[a:a+w*3]=bytes((250,250,250))*w
    return bytes(buf)

class CompositionTests(unittest.TestCase):
    def test_clear_composition(self):
        r=analyze_frame(frame([(30,40,190,220)]))
        self.assertEqual(r["warnings"],[])
        self.assertEqual(r["content_bounds"],[30,40,220,260])
    def test_caption_conflict_and_edge(self):
        r=analyze_frame(frame([(10,340,60,20)]))
        self.assertIn("CONTENT_IN_CAPTION_BAND",r["warnings"])
        self.assertIn("CONTENT_OUTSIDE_HORIZONTAL_SAFE_AREA",r["warnings"])
    def test_blank_and_small(self):
        self.assertIn("LOW_FOREGROUND_OCCUPANCY",analyze_frame(frame())["warnings"])
        self.assertIn("LIMITED_VERTICAL_CONTENT_SPAN",analyze_frame(frame([(80,100,100,40)]))["warnings"])
    def test_sample_scope_does_not_approve_release(self):
        r=analyze_samples({8:frame(),0:frame([(30,40,190,220)])})
        self.assertEqual([x["frame"] for x in r["observations"]],[0,8])
        self.assertFalse(r["editorial_approved"])
        self.assertFalse(r["production_approved"])
    def test_malformed_input_rejected(self):
        with self.assertRaises(Exception):analyze_frame(b"")
        with self.assertRaises(Exception):analyze_samples({})
