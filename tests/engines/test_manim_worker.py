"""N02.01 synthetic compiler and isolated-process regression."""
import copy
import json
import math
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from animation_studio.engines.manim_ce.compiler import check_scene,sample,easing
from animation_studio.engines.manim_ce import supervisor
from animation_studio.contracts.semantic import ValidationError,resource
from animation_studio.runtime.locks import StoreError

ROOT=Path(__file__).resolve().parents[2]
SCENE=json.loads((ROOT/"examples/contracts/orbit-v1.json").read_bytes())["scenes"][0]

class WorkerTests(unittest.TestCase):
    def test_orbit_absolute_frame_oracle(self):
        scene=copy.deepcopy(SCENE)
        check_scene(scene)
        for frame in (0,112,225,337,449):
            s=sample(scene,frame)
            angle=2*math.pi*frame/450
            self.assertAlmostEqual(s["planet"]["position"][0],2.5*math.cos(angle))
            self.assertAlmostEqual(s["planet"]["position"][1],2.5*math.sin(angle))
            self.assertEqual(s["center"]["position"],[0,0])
        self.assertEqual(sample(scene,225),sample(scene,225))
    def test_distinct_geometry_absolute_transforms(self):
        scene=copy.deepcopy(SCENE)
        scene.update(objects=[dict(id="box",type="rect",position=[0,0],width=1,height=2)],
                     relations=[],variables=[],events=[
            dict(id="move",op="move",target_id="box",start_frame=0,end_frame=100,easing="linear",params={"from":[0,0],"to":[2,0]}),
            dict(id="turn",op="rotate",target_id="box",start_frame=0,end_frame=100,easing="smooth",params={"from":0,"to":math.pi}),
            dict(id="size",op="scale",target_id="box",start_frame=100,end_frame=200,easing="linear",params={"from":1,"to":2}),
            dict(id="fade",op="fade",target_id="box",start_frame=200,end_frame=300,easing="linear",params={"from":1,"to":.5})],
            expected_motion=[dict(object_id="box",kind="move",start_frame=0,end_frame=100)])
        check_scene(scene)
        self.assertEqual(sample(scene,50)["box"]["position"],[1,0])
        self.assertAlmostEqual(sample(scene,50)["box"]["rotation_rad"],math.pi/2)
        self.assertEqual(sample(scene,150)["box"]["scale"],1.5)
        self.assertEqual(sample(scene,449)["box"]["opacity"],.5)
    def test_unimplemented_create_blocks(self):
        scene=copy.deepcopy(SCENE)
        scene["events"].append(dict(id="reveal",op="create",target_id="center",start_frame=0,end_frame=30,easing="linear",params={}))
        with self.assertRaises(ValidationError):
            check_scene(scene)
    def test_oversize_geometry_and_stroke_blocks(self):
        for update in ({"radius":100},{"style":{"stroke_width":100}}):
            scene=copy.deepcopy(SCENE)
            scene["objects"][0].update(update)
            with self.assertRaises(ValidationError):
                check_scene(scene)
    def test_easing_endpoints(self):
        for kind in ("linear","smooth","ease_in","ease_out"):
            self.assertEqual(easing(kind,0),0)
            self.assertEqual(easing(kind,1),1)
    @unittest.skipUnless(sys.platform=="linux","Linux process group")
    def test_real_process_timeout_and_sanitized_env(self):
        budget=resource("budgets.example.json")["budget"]
        actual=subprocess.Popen
        with tempfile.TemporaryDirectory() as tmp:
            stage=Path(tmp)/"worker"
            stage.mkdir()
            code="import os,time; assert 'GEMINI_API_KEY' not in os.environ; print('x'*100000,flush=True); time.sleep(30)"
            def fake(argv,**kwargs):
                return actual([sys.executable,"-I","-c",code],**kwargs)
            with patch.dict(os.environ,{"GEMINI_API_KEY":"synthetic_canary"}),patch.object(supervisor.subprocess,"Popen",side_effect=fake):
                with self.assertRaises(StoreError) as exc:
                    supervisor.run_worker(stage,"/usr/bin/false","/usr/bin/false",budget,timeout=1)
                self.assertEqual(exc.exception.reason,"WALL_TIMEOUT")
    @unittest.skipUnless(sys.platform=="linux","Linux process group")
    def test_real_process_logs_bounded(self):
        budget=resource("budgets.example.json")["budget"]
        actual=subprocess.Popen
        with tempfile.TemporaryDirectory() as tmp:
            stage=Path(tmp)/"worker"
            stage.mkdir()
            def fake(argv,**kwargs):
                return actual([sys.executable,"-I","-c","print('x'*100000)"],**kwargs)
            with patch.object(supervisor.subprocess,"Popen",side_effect=fake):
                metrics=supervisor.run_worker(stage,"/usr/bin/false","/usr/bin/false",budget,timeout=5)
            self.assertEqual(metrics["captured_log_bytes"],65536)

if __name__=="__main__":
    unittest.main()
