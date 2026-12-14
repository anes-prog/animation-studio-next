import unittest
from animation_studio.runtime.editorial import admission,compare_layout
from animation_studio.runtime.manifest import encode

class EditorialTests(unittest.TestCase):
    def test_selection(self):
        jobs=[{"scene_id":"demo","raw":encode({"scenes":[{"objects":[{"id":"heading","type":"text"},{"id":"ball","type":"circle"}]}]})}]
        self.assertEqual(admission(jobs,{"demo":["heading"]}),{"demo":("heading",)})
        for bad in ({"demo":["ball"]},{"missing":["heading"]},{"demo":["heading","heading"]}):
            with self.assertRaises(ValueError):admission(jobs,bad)
    def test_no_implicit_selection(self):
        self.assertEqual(admission([],None),{})
    def test_compare(self):
        def report(w):
            return {"samples":[{"frame":0,"warnings":w}],"authored_motion_fraction":.8}
        w={"code":"SMALL_TEXT","objects":["heading"]}
        before=report([w]);after=report([])
        p={"changes":[{"object_id":"heading"}]}
        self.assertTrue(compare_layout(before,after,p,{"status":"NO_SAMPLED_ISSUES"}))
        self.assertFalse(compare_layout(before,before,p,{"status":"NO_SAMPLED_ISSUES"}))
        self.assertFalse(compare_layout(before,after,p,{"status":"ISSUES"}))
        self.assertFalse(compare_layout(before,report([{"code":"TEXT_IN_CAPTION_BAND","objects":["other"]}]),p,{"status":"NO_SAMPLED_ISSUES"}))
