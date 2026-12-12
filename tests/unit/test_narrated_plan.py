"""Pure planning regression; no native import or provider call."""
import math
from pathlib import Path
import runpy
import unittest
P=runpy.run_path(str(Path(__file__).resolve().parents[2]/"examples/pilots/narrated/pilot.py"))
class NarratedPlanTests(unittest.TestCase):
    def test_anchor_phase_mapping(self):
        rows=[("w003",21312,35712),("w007",74112,107712),("w010",138912,170112),
              ("w013",208992,229392),("w014",231792,261792),("w015",270192,280992),
              ("w032",564432,584928),("w033",600000,610000),("w040",776000,792000)]
        t={"duration_frames":500,"scenes":[{"local":{"word_intervals":[{"word_id":w,"start_sample":a,"end_sample":b} for w,a,b in rows]}}]}
        plan=P["phase_plan"](t)
        self.assertEqual([x[0] for x in plan],[0,13,67,87,106,131,164,169,366,375,495,500])
        for f,phase in ((106,math.pi/2),(131,3*math.pi/2),(164,2*math.pi),(366,4*math.pi),(495,6*math.pi),(499,6*math.pi)):
            self.assertAlmostEqual(P["phase_at"](plan,f),phase)
        t["duration_frames"]=372
        with self.assertRaisesRegex(ValueError,"PILOT_DURATION"):P["phase_plan"](t)
    def test_graph_two_periods(self):
        a=P["graph_point"](0);b=P["graph_point"](.5);c=P["graph_point"](1)
        self.assertAlmostEqual(a[1],b[1]);self.assertAlmostEqual(b[1],c[1])
        self.assertLess(a[0],b[0]);self.assertLess(b[0],c[0])
        self.assertAlmostEqual(P["graph_point"](.125)[1]-a[1],1.45*.84)
        self.assertAlmostEqual(P["graph_point"](.625)[1]-a[1],1.45*.84)

    def test_master_filter_exact_sample_grid(self):
        m={"input_i":"-25.26","input_tp":"-7.23","input_lra":"1.1","input_thresh":"-35.66","target_offset":"0.69"}
        out=P["master_filter"](546,774400,m)
        self.assertIn("apad=pad_len=546,atrim=end_sample=774400",out)
        self.assertTrue(out.endswith("aresample=48000,atrim=end_sample=774400,asetpts=N/SR/TB"))
        with self.assertRaisesRegex(ValueError,"MASTER_GRID"):P["master_filter"](1600,774400,m)
        m["input_i"]="nan"
        with self.assertRaisesRegex(ValueError,"LOUDNESS_NONFINITE"):P["master_filter"](546,774400,m)
