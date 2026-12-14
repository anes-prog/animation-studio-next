import unittest
from copy import deepcopy
from animation_studio.quality.framing import propose_framing,SAFE

def scene():
    return {"camera":{"type":"fixed","position":[0,0],"zoom":1},"events":[{"op":"move","start_frame":0,"end_frame":450}],
            "objects":[{"id":"a","radius":2},{"id":"b","radius":1}],"relations":[{"type":"orbit","radius":2}],
            "duration_frames":450}

def diag(*bounds):
    return {"observations":[{"content_bounds":b} for b in bounds]}

class FramingTests(unittest.TestCase):
    def test_uniform_camera_preserves_geometry_and_timing(self):
        s=scene();old=deepcopy(s)
        r=propose_framing(s,diag([70,130,180,250],[80,140,190,260]))
        self.assertEqual(r["status"],"CANDIDATE")
        self.assertGreater(r["scale_factor"],1)
        self.assertEqual(s,old)
        corrected=r["candidate_scene"]
        self.assertEqual({k:v for k,v in corrected.items() if k!="camera"},
                         {k:v for k,v in s.items() if k!="camera"})
        self.assertFalse(r["auto_apply"])
        self.assertFalse(r["production_approved"])
        a,b,c,d=SAFE;x0,y0,x1,y1=r["projected_bounds"]
        self.assertTrue(a-1e-8<=x0<x1<=c+1e-8 and b-1e-8<=y0<y1<=d+1e-8)
    def test_existing_clipping_requires_review(self):
        self.assertEqual(propose_framing(scene(),diag([0,30,200,280]))["reason"],"POSSIBLE_EXISTING_CLIPPING")
    def test_animated_camera_never_replaced(self):
        s=scene();s["camera"]["type"]="animated"
        self.assertEqual(propose_framing(s,diag([70,130,180,250]))["reason"],"ANIMATED_CAMERA_REQUIRES_DIRECTOR")
    def test_cannot_force_wide_scene_to_fit(self):
        self.assertEqual(propose_framing(scene(),diag([5,20,265,420]))["reason"],"REQUIRES_LAYOUT_REDESIGN")
    def test_incomplete_samples(self):
        self.assertEqual(propose_framing(scene(),diag(None))["reason"],"INCOMPLETE_CONTENT_BOUNDS")
    def test_already_balanced(self):
        self.assertEqual(propose_framing(scene(),diag([28,32,219,322]))["reason"],"ALREADY_WITHIN_TARGET")
    def test_caption_conflict_proposal(self):
        r=propose_framing(scene(),diag([55,130,185,355]))
        self.assertEqual(r["status"],"CANDIDATE")
        self.assertLessEqual(r["projected_bounds"][3],SAFE[3]+1e-8)
