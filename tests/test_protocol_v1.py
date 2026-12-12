"""Targeted offline candidate regression; no rendering or provider calls."""
import copy
import json
import sys
import unittest
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_protocol_v1 import ProtocolError, validate_job, validate_envelope, ResolvedJob, safe_relative

FIXTURE = ROOT / "examples/contracts/orbit-v1.json"


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.job = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.scene = self.job["scenes"][0]

    def validate(self):
        return validate_job(json.dumps(self.job).encode("utf-8"))

    def reject(self):
        with self.assertRaises(ProtocolError):
            self.validate()

    def test_valid_fixture(self):
        self.assertEqual(validate_job(FIXTURE.read_bytes())["job_id"], "orbit_fixture")

    def test_unknown_field(self):
        self.scene["shell_command"] = "not executed"
        self.reject()

    def test_unsupported_version(self):
        self.job["schema_version"] = "2.0"
        self.reject()

    def test_duplicate_json_key(self):
        with self.assertRaises(ProtocolError):
            validate_job(b'{"a":1,"a":2}')

    def test_nonfinite(self):
        self.scene["objects"][0]["radius"] = float("nan")
        self.reject()

    def test_exponent_overflow(self):
        with self.assertRaises(ProtocolError):
            validate_job(b'{"x":1e999}')

    def test_duplicate_object(self):
        self.scene["objects"].append(copy.deepcopy(self.scene["objects"][0]))
        self.reject()

    def test_dangling_reference(self):
        self.scene["relations"][0]["center"] = "missing"
        self.reject()

    def test_relation_cycle(self):
        self.scene["relations"].append({"type":"orbit","child":"center","center":"planet","angle_var":"theta","radius":1})
        self.reject()

    def test_bad_span(self):
        self.scene["events"][0]["end_frame"] = 451
        self.reject()

    def test_conflicting_write(self):
        event = copy.deepcopy(self.scene["events"][0])
        event["id"] = "other"
        self.scene["events"].append(event)
        self.reject()

    def test_adjacent_half_open_intervals(self):
        event = copy.deepcopy(self.scene["events"][0])
        self.scene["events"][0]["end_frame"] = 225
        event.update(id="other", start_frame=225)
        self.scene["events"].append(event)
        self.validate()

    def test_variable_bounds(self):
        self.scene["events"][0]["params"]["to"] = 100
        self.reject()

    def test_group_cycle(self):
        self.scene["objects"].append({"id":"loop","type":"group","position":[0,0],"children":["loop"]})
        self.reject()

    def test_relation_write_conflict(self):
        self.scene["events"].append({"id":"move","op":"move","target_id":"planet","start_frame":0,"end_frame":1,"params":{"from":[0,0],"to":[1,1]},"easing":"linear"})
        self.reject()

    def test_incompatible_silent_final(self):
        self.job["job_kind"] = "final"
        self.scene["duration_frames"] = 1800
        self.reject()

    def test_canonical_defaults_and_order(self):
        first = ResolvedJob.parse(FIXTURE.read_bytes())
        self.scene["objects"][0]["opacity"] = 1.0
        self.scene["objects"][0]["rotation_rad"] = -0.0
        second = ResolvedJob.parse(json.dumps(self.job, sort_keys=True).encode())
        self.assertEqual(first.sha256, second.sha256)
        self.assertEqual(first.sha256, hashlib.sha256(first.canonical_bytes).hexdigest())
        self.assertEqual(first.total_frames, 450)
        self.assertEqual(first.scene_ids, ("orbit_demo",))

    def test_unpaired_surrogate(self):
        self.scene["visual_goal"] = chr(0xD800)
        self.reject()

    def test_unsafe_paths(self):
        for path in ("../x", "x/../y", "C:/x", "x/CON.txt", "x/a.", "x\\y"):
            with self.subTest(path=path), self.assertRaises(ProtocolError):
                safe_relative(path)

    def test_missing_font(self):
        self.scene["objects"].append(dict(id="label", type="text", position=[0,0], text="Orbit", font_id="missing", size_px=20, align="center"))
        self.reject()

    def test_camera_fixed_conflict(self):
        self.scene["events"].append(dict(id="zoom", op="camera_zoom", target_id="camera", start_frame=0, end_frame=20, params={"from":1,"to":2}, easing="linear"))
        self.reject()
        self.scene["camera"]["type"] = "animated"
        self.validate()

    def test_invisible_expected_motion(self):
        self.scene["objects"][1]["opacity"] = 0
        self.reject()

    def test_group_transform_conflict(self):
        self.scene["objects"].append({"id":"group_a","type":"group","position":[0,0],"children":["center"]})
        self.scene["events"] += [
            dict(id="move_group",op="move",target_id="group_a",start_frame=0,end_frame=20,params={"from":[0,0],"to":[1,1]},easing="linear"),
            dict(id="rotate_center",op="rotate",target_id="center",start_frame=0,end_frame=20,params={"from":0,"to":1},easing="linear")]
        self.reject()

    def test_numeric_range(self):
        self.scene["objects"][0]["radius"] = 2**53
        self.reject()

    def test_narrated_fixture(self):
        raw = (ROOT / "examples/contracts/narrated-v1.json").read_bytes()
        self.assertEqual(validate_job(raw)["audio_mode"], "narrated")

    def test_bad_timeline_and_caption(self):
        raw = (ROOT / "examples/contracts/narrated-v1.json").read_bytes()
        for key in ("samples", "word", "hash", "path", "text"):
            self.job = json.loads(raw)
            if key == "samples":
                self.job["timeline"]["total_samples"] -= 1
            elif key == "word":
                self.job["timeline"]["captions"][0]["word_ids"] = ["unknown"]
            elif key == "hash":
                self.job["tts_manifests"][0]["wav_sha256"] = "2"*64
            elif key == "text":
                self.job["timeline"]["captions"][0]["text"] = "Wrong."
            else:
                self.job["asset_manifest"][0]["relative_path"] = "audio/CON.wav"
            with self.subTest(key=key):
                self.reject()

    def test_error_envelope(self):
        data = dict(code=6,phase="render",message="synthetic failure",scene_id=None,retryable=False,evidence_path="evidence/error.json")
        self.assertEqual(validate_envelope(json.dumps(data).encode(),"error")["code"], 6)
        data["evidence_path"] = "../error.json"
        with self.assertRaises(ProtocolError):
            validate_envelope(json.dumps(data).encode(),"error")

    def test_worker_input_and_result(self):
        h = "1"*64
        request = dict(schema_version="1.0",job_id="orbit",scene_id="scene",job_sha256=h,scene_sha256=h,profile_id="math",profile_lock_sha256=h,renderer_commit="a"*40,asset_ids=[],render_mode="preview",expected_frames=450,budget_id="pilot")
        self.assertEqual(validate_envelope(json.dumps(request).encode(),"worker_input")["expected_frames"],450)
        request["command"] = "not permitted"
        with self.assertRaises(ProtocolError):
            validate_envelope(json.dumps(request).encode(),"worker_input")
        result = dict(schema_version="1.0",job_id="orbit",scene_id="scene",job_sha256=h,scene_sha256=h,status="succeeded",artifacts=[dict(relative_path="segment.mp4",sha256=h,byte_count=1)],frame_count=450,metrics=None,gates=[],error=None)
        self.assertEqual(validate_envelope(json.dumps(result).encode(),"worker_result")["status"],"succeeded")
        result["artifacts"] = []
        with self.assertRaises(ProtocolError):
            validate_envelope(json.dumps(result).encode(),"worker_result")

    def test_budget_shape_not_runtime_approval(self):
        budget = dict(schema_version="1.0",budget_id="synthetic",max_document_bytes=100,max_depth=8,max_frames=450,max_objects=10,max_events=10,max_points=100,max_assets=2,max_asset_bytes=100,max_wall_seconds=5,max_rss_bytes=1000,max_scratch_bytes=1000,max_threads=1)
        self.assertEqual(validate_envelope(json.dumps(budget).encode(),"budget")["max_frames"],450)
        budget["max_threads"] = 0
        with self.assertRaises(ProtocolError):
            validate_envelope(json.dumps(budget).encode(),"budget")


if __name__ == "__main__":
    unittest.main()
