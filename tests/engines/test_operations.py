"""Pure compiler cases, no native imports."""
import copy
import math
import json
from pathlib import Path
import unittest
from animation_studio.engines.manim_ce.compiler import sample, check_scene, camera_state, arc_point, reveal_points
from animation_studio.engines.manim_ce.fonts import check_font_manifest
from animation_studio.contracts.semantic import ValidationError

ROOT=Path(__file__).resolve().parents[2]
BASE=json.loads((ROOT/"examples/contracts/orbit-v1.json").read_bytes())["scenes"][0]
def obj(i,t,p,**kw): return dict(id=i,type=t,position=p,**kw)
def event(i,op,target,a,b,p): return dict(id=i,op=op,target_id=target,start_frame=a,end_frame=b,params=p,easing="linear")
def scene(objects,events,**kw):
    s=copy.deepcopy(BASE)
    s.update(objects=objects,events=events,relations=[],variables=[],expected_motion=[dict(object_id=objects[0]["id"],kind="move",start_frame=0,end_frame=450)])
    s.update(kw)
    return s

class OperationTests(unittest.TestCase):
    def test_group_transform_world_pose(self):
        s=scene([obj("g","group",[1,2],children=["c"],rotation_rad=math.pi/2,scale=2,opacity=.5,z_index=2),
                 obj("c","circle",[1,0],radius=.3,z_index=1)],[])
        c=sample(s,0)["c"]
        self.assertAlmostEqual(c["position"][0],1)
        self.assertAlmostEqual(c["position"][1],4)
        self.assertEqual((c["scale"],c["opacity"],c["z_index"]),(2,.5,3))
    def test_group_motion_carry(self):
        s=scene([obj("g","group",[0,0],children=["c"]),obj("c","circle",[1,0],radius=.3)],
                [event("m","move","g",10,100,{"from":[0,0],"to":[2,0]})])
        self.assertEqual(sample(s,9)["c"]["position"],[1,0])
        self.assertEqual(sample(s,55)["c"]["position"],[2,0])
        self.assertEqual(sample(s,100)["c"]["position"],[3,0])
    def test_path_arc_length_unequal_segments(self):
        self.assertEqual(arc_point([[0,0],[1,0],[1,3]],.5),[1,1])
        self.assertEqual(arc_point([[0,0],[0,0],[2,0]],0),[0,0])
    def test_reveal_prefix_unequal_segments(self):
        self.assertEqual(reveal_points([[0,0],[1,0],[1,3]],.5),[[0,0],[1,0],[1,1]])
        self.assertEqual(reveal_points([[0,0],[4,0]],.25),[[0,0],[1,0]])
    def test_path_world_transform(self):
        s=scene([obj("marker","circle",[0,0],radius=.2),obj("path","polyline",[1,2],points=[[0,0],[1,0],[1,3]],scale=2)],
            [event("drive","animate_variable","p",0,450,{"from":0,"to":1})],
            variables=[dict(id="p",initial=0,min=0,max=1)],relations=[dict(type="follow_path",target="marker",path_id="path",progress_var="p")])
        self.assertEqual(sample(s,225)["marker"]["position"],[3,4])
    def test_style_interpolation(self):
        s=scene([obj("c","circle",[0,0],radius=1)],[event("color","style","c",0,100,{"from":{"fill":"#000000","stroke_width":2},"to":{"fill":"#FFFFFF","stroke_width":4}})])
        self.assertEqual(sample(s,50)["c"]["style"]["fill"],"#808080")
        self.assertEqual(sample(s,200)["c"]["style"]["stroke_width"],4)
    def test_create_reveal_and_carry(self):
        s=scene([obj("p","line",[0,0],start=[0,0],end=[2,0])],[event("draw","create","p",100,200,{})])
        check_scene(s)
        self.assertEqual([sample(s,i)["p"]["reveal"] for i in (0,100,150,200,449)],[0,0,.5,1,1])
    def test_morph_hidden_template(self):
        s=scene([obj("c","rect",[0,0],width=2,height=2),obj("t","circle",[0,0],radius=1,opacity=0)],
                [event("m","morph","c",0,200,{"to_object_id":"t"})])
        check_scene(s)
        self.assertEqual(sample(s,100)["c"]["morph"],("t",.5))
        self.assertEqual(sample(s,449)["t"]["opacity"],0)
        s["objects"][1]["opacity"]=1
        with self.assertRaises(ValidationError): check_scene(s)
    def test_camera_pan_zoom_concurrent(self):
        s=scene([obj("c","circle",[0,0],radius=1)],
          [event("p","camera_pan","camera",0,200,{"from":[0,0],"to":[2,0]}),
           event("z","camera_zoom","camera",0,200,{"from":1,"to":2})],camera={"type":"animated"})
        check_scene(s)
        self.assertEqual(camera_state(s,100),{"position":[1,0],"zoom":1.5})
    def test_group_relation_blocked(self):
        s=scene([obj("g","group",[0,0],children=["c"]),obj("c","circle",[0,0],radius=1),obj("p","circle",[0,0],radius=.1)],[],
                relations=[dict(type="orbit",child="p",center="c",angle_var="a",radius=1)],variables=[dict(id="a",initial=0,min=0,max=1)])
        with self.assertRaises(ValidationError): check_scene(s)
    def test_font_manifest_rejects_arbitrary_assets(self):
        with self.assertRaises(ValidationError):
            check_font_manifest({"scenes":[BASE],"asset_manifest":[{"asset_id":"arbitrary"}]})
    def test_alpha_and_axis_limits(self):
        s=scene([obj("a","axes",[0,0],x={"min":-2,"max":2,"step":.01},y={"min":-1,"max":1,"step":1})],[])
        with self.assertRaises(ValidationError): check_scene(s)

if __name__=="__main__": unittest.main()
