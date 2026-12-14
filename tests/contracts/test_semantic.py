"""Static contract gates: synthetic input only, no renderer."""
import copy
import json
from pathlib import Path
import unittest

from animation_studio.contracts.semantic import validate, ValidationError, resource
from animation_studio._protocol.tools.validate_protocol_v1 import ResolvedJob

ROOT = Path(__file__).resolve().parents[2]
RAW = (ROOT/"examples/contracts/orbit-v1.json").read_bytes()


class SemanticTests(unittest.TestCase):
    def setUp(self):
        self.job = json.loads(RAW)
        self.job["budget_id"] = "pilot_math_2d_v1"
        self.scene = self.job["scenes"][0]

    def check(self):
        return validate(json.dumps(self.job).encode())

    def reject(self, code, reason):
        with self.assertRaises(ValidationError) as e:
            self.check()
        self.assertEqual(e.exception.code,code)
        self.assertEqual(e.exception.reason,reason)
        return e.exception.pointer

    def test_exact_legacy_fixtures(self):
        for name in ("orbit","narrated"):
            raw=(ROOT/f"examples/contracts/{name}-v1.json").read_bytes()
            result=validate(raw)
            self.assertEqual(result.job.sha256,ResolvedJob.parse(raw).sha256)
            self.assertTrue(result.legacy_fixture_budget)

    def test_structurally_different_scene_counts(self):
        one=self.check()
        self.scene["duration_frames"]=225
        self.scene["events"][0]["end_frame"]=225
        self.scene["expected_motion"][0]["end_frame"]=225
        second=copy.deepcopy(self.scene)
        second.update(scene_id="linear_demo",objects=[dict(id="box",type="rect",position=[0,0],width=1,height=1)],
            variables=[],relations=[],events=[dict(id="slide",op="move",target_id="box",start_frame=0,end_frame=225,
                params={"from":[0,0],"to":[2,0]},easing="linear")],
            expected_motion=[dict(object_id="box",start_frame=0,end_frame=225,kind="move")])
        self.job["scenes"].append(second)
        two=self.check()
        self.assertEqual(len(one.job.scene_ids),1)
        self.assertEqual(len(two.job.scene_ids),2)
        self.assertEqual(two.job.total_frames,450)

    def test_unknown_budget(self):
        self.job["budget_id"]="arbitrary"
        self.reject(5,"UNKNOWN_BUDGET")

    def test_modified_legacy_fixture_not_approved(self):
        self.job["budget_id"]="pilot"
        self.job["seed"]=2
        self.reject(5,"LEGACY_BUDGET_FIXTURE_ONLY")

    def test_private_production_blocked(self):
        self.job["mode"]="private"
        self.reject(5,"PRODUCTION_BUDGET_UNAVAILABLE")

    def test_frame_budget(self):
        self.scene["duration_frames"]=601
        self.reject(5,"BUDGET_FRAMES")

    def test_object_budget(self):
        self.scene["objects"] += [dict(id=f"extra{i}",type="circle",position=[0,0],radius=1) for i in range(63)]
        self.reject(5,"BUDGET_OBJECTS")

    def test_event_budget(self):
        self.scene["events"] *= 129
        self.reject(5,"BUDGET_EVENTS")

    def test_points_budget(self):
        self.scene["objects"].append(dict(id="curve",type="curve",position=[0,0],points=[[i,0] for i in range(2049)]))
        self.scene["required_capabilities"].append("graph")
        self.reject(5,"BUDGET_POINTS")

    def test_axis_tick_budget(self):
        self.scene["objects"].append(dict(id="axes",type="axes",position=[0,0],x={"min":0,"max":1,"step":1e-12},y={"min":0,"max":1,"step":1}))
        self.scene["required_capabilities"].append("graph")
        self.reject(5,"AXIS_TICK_BUDGET")

    def test_unknown_capability(self):
        self.scene["required_capabilities"].append("untrusted")
        self.reject(3,"UNKNOWN_CAPABILITY")

    def test_underdeclared_capability(self):
        self.scene["required_capabilities"]=["geometry"]
        self.assertEqual(self.reject(3,"CAPABILITY_UNDERDECLARED"),"/scenes/0/required_capabilities")

    def test_degenerate_line(self):
        self.scene["objects"].append(dict(id="line",type="line",position=[0,0],start=[1,1],end=[1,1]))
        self.reject(2,"DEGENERATE_LINE")

    def test_degenerate_path(self):
        self.scene["objects"].append(dict(id="line",type="polyline",position=[0,0],points=[[1,1],[1,1]]))
        self.reject(2,"DEGENERATE_PATH")

    def test_unknown_target_pointer(self):
        self.scene["events"][0]["target_id"]="missing"
        self.assertEqual(self.reject(2,"UNKNOWN_VARIABLE"),"/scenes/0/events/0/target_id")

    def test_overlapping_writes(self):
        other=copy.deepcopy(self.scene["events"][0])
        other["id"]="other"
        self.scene["events"].append(other)
        self.reject(2,"SCENE_SEMANTICS")

    def test_fixed_camera_transform(self):
        for position,zoom in (([0,0],1),([1.5,-2],1.25),([-8,8],.5),([8,-8],3)):
            with self.subTest(position=position,zoom=zoom):
                self.scene["camera"].update(position=position,zoom=zoom)
                camera=self.check().job.as_dict()["scenes"][0]["camera"]
                self.assertEqual(camera["position"],position)
                self.assertEqual(camera["zoom"],zoom)

    def test_fixed_camera_transform_out_of_range(self):
        for position,zoom in (([8.001,0],1),([0,-8.001],1),([0,0],.499),([0,0],3.001)):
            with self.subTest(position=position,zoom=zoom):
                self.scene["camera"].update(position=position,zoom=zoom)
                self.assertEqual(self.reject(3,"FIXED_CAMERA_TRANSFORM_OUT_OF_RANGE"),"/scenes/0/camera")

    def test_fixed_camera_still_rejects_animation(self):
        self.scene["events"].append(dict(id="pan",op="camera_pan",target_id="camera",
            start_frame=0,end_frame=450,params={"from":[0,0],"to":[1,0]},easing="linear"))
        self.scene["required_capabilities"].append("camera")
        self.reject(2,"INVALID_CAMERA_TARGET")

    def test_closed_schema_and_safe_pointer(self):
        self.scene["objects"][0]["private_canary"]="never echo"
        p=self.reject(2,"SCHEMA_VIOLATION")
        self.assertNotIn("private_canary",p)

    def test_bad_json(self):
        for raw in (b'{"x":1,"x":2}',b'{"a":NaN}',b'{"a":1e999}',b' '*2000001):
            with self.subTest(raw=raw[:30]), self.assertRaises(ValidationError):
                validate(raw)

    def test_asset_path_and_bytes(self):
        asset=json.loads((ROOT/"examples/contracts/narrated-v1.json").read_bytes())["asset_manifest"][0]
        self.job["asset_manifest"]=[asset]
        asset["relative_path"]="audio/CON.wav"
        self.assertEqual(self.reject(2,"UNSAFE_ASSET_PATH"),"/asset_manifest/0/relative_path")
        asset["relative_path"]="../escape.wav"
        self.reject(2,"SCHEMA_VIOLATION")
        asset["relative_path"]="audio/fixture.wav"
        asset["byte_count"]=67108865
        self.reject(5,"BUDGET_ASSET_BYTES")

    def test_policy_snapshots_exact(self):
        for name in ("capability-map-v1.json","budgets.example.json"):
            self.assertEqual(resource(name),json.loads((ROOT/"config"/name).read_bytes()))


if __name__ == "__main__":
    unittest.main()
