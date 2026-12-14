import unittest
from animation_studio.quality.layout import indices,inspect_layout,summarize,screen_bounds

class LayoutTests(unittest.TestCase):
    def test_projection(self):
        self.assertEqual(screen_bounds([-1,-1,1,1],{"position":[0,0],"zoom":1}),[105,210,165,270])
    def test_small_text_and_caption(self):
        r=inspect_layout([("label","text",[-1,-4,1,-3.9])],{"position":[0,0],"zoom":1})
        self.assertEqual({x["code"] for x in r["warnings"]},{"SMALL_TEXT","TEXT_IN_CAPTION_BAND"})
    def test_text_overlap_only(self):
        r=inspect_layout([("a","circle",[-1,-1,1,1]),("b","circle",[-1,-1,1,1]),("label","text",[-1,-1,1,1])],{"position":[0,0],"zoom":1})
        self.assertEqual(len([w for w in r["warnings"] if w["code"]=="POSSIBLE_TEXT_OVERLAP"]),2)
    def test_motion_union(self):
        r=summarize({"duration_frames":100,"events":[{"op":"move","start_frame":0,"end_frame":20},{"op":"rotate","start_frame":10,"end_frame":30},{"op":"fade","start_frame":0,"end_frame":100}]},[])
        self.assertEqual(r["authored_motion_fraction"],.3)
        self.assertIn("LOW_AUTHORED_MOTION_COVERAGE",r["warnings"])
        self.assertFalse(r["production_approved"])
    def test_sample_budget(self):
        self.assertEqual(len(indices(620)),12)
        self.assertEqual(indices(1),[0])
        self.assertEqual(indices(620)[-1],619)
