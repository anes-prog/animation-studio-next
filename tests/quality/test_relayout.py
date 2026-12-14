import unittest
from copy import deepcopy
from animation_studio.quality.relayout import propose_text_layout

def fixture():
    scene={"scene_id":"demo","camera":{"type":"fixed"},"objects":[
        {"id":"heading","type":"text","position":[0,-3.5],"size_px":32},
        {"id":"diagram","type":"circle","position":[0,0],"radius":1}],
        "events":[],"relations":[],"expected_motion":[]}
    layout={"samples":[{"objects":[{"object_id":"heading","bounds":[95,340,175,350]},
        {"object_id":"diagram","bounds":[105,210,165,270]}],
        "warnings":[{"code":"TEXT_IN_CAPTION_BAND","objects":["heading"]}]}]}
    return scene,layout

class RelayoutTests(unittest.TestCase):
    def test_move_independent_text_only(self):
        s,l=fixture();before=deepcopy(s)
        r=propose_text_layout(s,l,["heading"])
        self.assertEqual(r["status"],"CANDIDATE")
        self.assertEqual(s,before)
        self.assertEqual(r["candidate_scene"]["objects"][1],s["objects"][1])
        self.assertEqual(r["candidate_scene"]["events"],s["events"])
        self.assertFalse(r["auto_apply"])
        self.assertLessEqual(r["changes"][0]["predicted_bounds"][3],322)
    def test_no_implicit_authorization(self):
        s,l=fixture()
        self.assertEqual(propose_text_layout(s,l,[])["status"],"NO_PROPOSAL")
    def test_animated_text_untouched(self):
        s,l=fixture();s["events"]=[{"op":"move","target_id":"heading"}]
        self.assertEqual(propose_text_layout(s,l,["heading"])["status"],"NO_PROPOSAL")
    def test_grouped_text_untouched(self):
        s,l=fixture();s["objects"].append({"id":"g","type":"group","children":["heading"]})
        self.assertEqual(propose_text_layout(s,l,["heading"])["status"],"NO_PROPOSAL")
    def test_nontext_rejected(self):
        s,l=fixture()
        with self.assertRaises(ValueError):propose_text_layout(s,l,["diagram"])
