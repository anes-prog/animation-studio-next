import unittest
import math
from animation_studio.engines.manim_ce.compiler import color,split_color,check_scene,sample
from animation_studio.engines.manim_ce.objects import factory

def scene():
    return {"objects":[
      {"id":"ring","type":"circle","position":[0,0],"radius":2,"opacity":.5,"style":{"fill":"#00000000","stroke":"#FFFFFF80","stroke_width":4}},
      {"id":"label","type":"text","position":[0,3],"font_id":"dejavu_sans","align":"center","size_px":32,"text":"A vector","style":{"fill":"#FF0000"}}],
      "variables":[],"relations":[],"camera":{"type":"fixed"},"duration_frames":60,
      "events":[{"id":"highlight","op":"style","target_id":"label","start_frame":0,"end_frame":60,"easing":"linear","params":{"from":{"fill":"#FF0000"},"to":{"fill":"#00FF00"}}}],
      "expected_motion":[{"object_id":"label","kind":"style","start_frame":0,"end_frame":60}]}

class AlphaAndTextStyle(unittest.TestCase):
    def test_interpolation_and_native_opacity(self):
        self.assertEqual(color("#FFFFFF00","#FFFFFF",.5),"#FFFFFF80")
        self.assertEqual(color("#FF0000","#00FF00",.5),"#808000")
        self.assertEqual(split_color("#00000000"),("#000000",0))
        self.assertAlmostEqual(split_color("#FFFFFF80")[1],128/255)
        s=scene();check_scene(s)
        from manim import tempconfig
        with tempconfig({"renderer":"cairo","frame_width":9,"frame_height":16,"pixel_width":540,"pixel_height":960}):
            f=factory(s);ring,label=f(sample(s,30))
            self.assertAlmostEqual(float(ring.get_fill_opacity()),0)
            self.assertAlmostEqual(float(ring.get_stroke_opacity()),.5*128/255)
            self.assertEqual(label.get_fill_color().to_hex().upper(),"#808000")
    def test_text_style_scope(self):
        s=scene();s["events"][0]["params"]={"from":{"stroke_width":1},"to":{"stroke_width":4}}
        with self.assertRaisesRegex(ValueError,"TEXT_STYLE_FILL_ONLY"):check_scene(s)

if __name__=="__main__":unittest.main()
