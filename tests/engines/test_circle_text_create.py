"""Native Cairo pixel and state regressions for circle/text creation."""
import copy, unittest
import numpy as np
from animation_studio.engines.manim_ce.compiler import check_scene,sample
from animation_studio.engines.manim_ce.objects import factory

def scene():
    objects=[
        {"id":"disc","type":"circle","position":[0,-2],"radius":1.5,"style":{"fill":"#00FF00","stroke":"#FF0000","stroke_width":6}},
        {"id":"label","type":"text","position":[0,2],"font_id":"dejavu_sans","size_px":72,"align":"center","text":"Vector","style":{"fill":"#FFFFFF"}},
        {"id":"line","type":"line","position":[-2,-5],"start":[0,0],"end":[4,0],"style":{"stroke":"#00FFFF","stroke_width":4}}]
    events=[{"id":"create_"+o["id"],"op":"create","target_id":o["id"],"start_frame":60,"end_frame":300,"params":{},"easing":"linear"} for o in objects]
    return {"scene_id":"create_fixture","visual_goal":"Native closed outline and glyph creation","claim_ids":[],"style_id":"default",
            "objects":objects,"events":events,"relations":[],"variables":[],"camera":{"type":"fixed"},"duration_frames":450,
            "expected_motion":[{"object_id":o["id"],"kind":"reveal","start_frame":60,"end_frame":300} for o in objects],
            "required_capabilities":["geometry","text","continuous_motion"]}

class CircleTextCreateTests(unittest.TestCase):
    def test_absolute_timing_and_unsupported_create(self):
        s=scene();check_scene(s)
        for oid in ("disc","label","line"):
            self.assertEqual([sample(s,f)[oid]["reveal"] for f in (0,60,180,300,449)],[0,0,.5,1,1])
        bad=copy.deepcopy(s);bad["objects"][0].update(type="rect",width=1,height=1)
        with self.assertRaisesRegex(ValueError,"CREATE_REQUIRES_OPEN_PATH"):check_scene(bad)
        bad=copy.deepcopy(s);bad["events"].append({**bad["events"][0],"id":"other"})
        with self.assertRaisesRegex(ValueError,"REPEATED_CREATE"):check_scene(bad)

    def test_actual_native_pixels_and_completed_geometry(self):
        from manim import tempconfig
        from manim.camera.camera import Camera
        s=scene()
        with tempconfig({"renderer":"cairo","pixel_width":540,"pixel_height":960,"frame_width":9,"frame_height":16,
                         "background_color":"#101820","background_opacity":1}):
            build=factory(s)
            cam=Camera(pixel_width=540,pixel_height=960,frame_width=9,frame_height=16,
                       background_color="#101820",background_opacity=1)
            def pixels(states):
                cam.reset();cam.capture_mobjects(build(states));return np.asarray(cam.pixel_array).copy()[:,:,:3]
            def counts(rgb):
                r,g,b=[rgb[:,:,i].astype(int) for i in range(3)]
                return (int(((r>170)&(g<110)&(b<110)).sum()),
                        int(((g>100)&(r<100)&(b<100)).sum()),
                        int(((r>180)&(g>180)&(b>180)).sum()),
                        int(((r<100)&(g>150)&(b>150)).sum()))
            frames=[pixels(sample(s,f)) for f in (0,60,120,180,240,270,300,449)]
            cs=[counts(f) for f in frames]
            print("NATIVE_CREATE_PIXELS",cs)
            self.assertEqual(cs[0],(0,0,0,0))
            self.assertEqual(cs[1],(0,0,0,0))
            self.assertTrue(0<cs[2][0]<cs[3][0]<cs[4][0])
            self.assertEqual([cs[i][1] for i in (2,3,4)],[0,0,0])
            self.assertGreater(cs[5][1],0);self.assertGreater(cs[6][1],cs[5][1])
            self.assertTrue(0<cs[2][2]<cs[3][2]<cs[4][2]<cs[6][2])
            self.assertTrue(0<cs[2][3]<cs[3][3]<cs[6][3])
            self.assertTrue(np.array_equal(frames[-2],frames[-1]))
            plain=copy.deepcopy(s);plain["events"]=[]
            self.assertTrue(np.array_equal(frames[-1],pixels(sample(plain,449))))
            for f in (120,180,240):
                label=build(sample(s,f))[1]
                np.testing.assert_allclose(label.get_center(),[0,2,0],atol=1e-6)

if __name__=="__main__":unittest.main()
