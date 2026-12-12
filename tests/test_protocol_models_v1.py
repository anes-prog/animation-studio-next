"""Additional typed-boundary regression using synthetic fixtures only."""
import dataclasses
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_protocol_v1 import ResolvedJob, ProtocolError
from protocol_models_v1 import scenes, assets, narration, timeline, WorkerInputModel, WorkerResultModel


def raw(data):
    return json.dumps(data).encode()


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.job = ResolvedJob.parse((ROOT / "examples/contracts/orbit-v1.json").read_bytes())
        self.scene = scenes(self.job)[0]
        self.request = dict(schema_version="1.0", job_id=self.job.job_id, scene_id=self.scene.scene_id,
                            job_sha256=self.job.sha256, scene_sha256=self.scene.sha256,
                            profile_id="math", profile_lock_sha256="1"*64,
                            renderer_commit=self.job.as_dict()["renderer_commit"], asset_ids=[],
                            render_mode="preview", expected_frames=self.scene.duration_frames, budget_id="pilot")

    def test_typed_models_immutable(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            self.scene.duration_frames = 1
        self.assertEqual(self.scene.duration_frames,450)
        self.assertIsNone(timeline(self.job))
        j = ResolvedJob.parse((ROOT / "examples/contracts/narrated-v1.json").read_bytes())
        self.assertEqual(narration(j)[0].word_ids, ("word_a",))
        self.assertEqual(timeline(j).total_samples, 720000)
        self.assertEqual(assets(j)[0].kind,"audio")

    def test_request_binding(self):
        request = WorkerInputModel.parse(raw(self.request))
        self.assertEqual(request.bind(self.job),self.scene)
        for key,value in [("expected_frames",451),("scene_sha256","2"*64),("job_id","other"),("asset_ids",["unknown"]),("renderer_commit","b"*40),("budget_id","other")]:
            invalid = dict(self.request, **{key:value})
            with self.subTest(key=key), self.assertRaises(ProtocolError):
                WorkerInputModel.parse(raw(invalid)).bind(self.job)

    def test_result_binding(self):
        request = WorkerInputModel.parse(raw(self.request))
        result = {k:self.request[k] for k in ("schema_version","job_id","scene_id","job_sha256","scene_sha256")}
        result.update(status="succeeded",artifacts=[dict(relative_path="segment.mp4",sha256="1"*64,byte_count=10)],frame_count=450,metrics=None,gates=[],error=None)
        WorkerResultModel.parse(raw(result)).bind(request)
        result["frame_count"] = 449
        with self.assertRaises(ProtocolError):
            WorkerResultModel.parse(raw(result)).bind(request)


if __name__ == "__main__":
    unittest.main()
