"""Targeted offline candidate regression; no rendering or provider calls."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_protocol_v1 import ProtocolError, validate_job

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


if __name__ == "__main__":
    unittest.main()
