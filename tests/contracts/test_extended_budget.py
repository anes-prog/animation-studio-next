"""Regression: extension does not loosen the frozen v1 pilot contract."""
import json
import unittest
from pathlib import Path
from animation_studio.contracts.semantic import budget_for,EXTENDED_BUDGET_ID,EXTENDED_MAX_FRAMES,validate,ValidationError
from animation_studio.engines.registry import MATH_2D,MATH_2D_EXTENDED
from animation_studio._protocol.tools import validate_protocol_v1 as ref

class ExtendedBudgetTests(unittest.TestCase):
    def test_only_frame_limit_differs(self):
        base=budget_for(MATH_2D.budget_id)
        extended=budget_for(EXTENDED_BUDGET_ID)
        self.assertEqual(base["max_frames"],600)
        self.assertEqual(extended["max_frames"],620)
        self.assertEqual({k:v for k,v in base.items() if k not in ("budget_id","max_frames")},
                         {k:v for k,v in extended.items() if k not in ("budget_id","max_frames")})
        self.assertEqual(MATH_2D.lock_sha256,MATH_2D_EXTENDED.lock_sha256)
        self.assertEqual(MATH_2D_EXTENDED.budget_id,EXTENDED_BUDGET_ID)

    def test_actual_admission_boundaries(self):
        fixture=Path(__file__).resolve().parents[2]/"examples/contracts/orbit-v1.json"
        data=json.loads(fixture.read_bytes())
        for budget_id,frames,accepted in (
            (MATH_2D.budget_id,600,True),
            (MATH_2D.budget_id,601,False),
            (EXTENDED_BUDGET_ID,616,True),
            (EXTENDED_BUDGET_ID,620,True),
            (EXTENDED_BUDGET_ID,621,False),
        ):
            with self.subTest(budget=budget_id,frames=frames):
                data["budget_id"]=budget_id
                data["scenes"][0]["duration_frames"]=frames
                raw=json.dumps(data).encode()
                if accepted:
                    self.assertEqual(validate(raw).job.total_frames,frames)
                else:
                    with self.assertRaises(ValidationError):validate(raw)
                if frames>600:
                    with self.assertRaises(ref.ProtocolError):ref.ResolvedJob.parse(raw)

    def test_extended_budget_does_not_admit_private_jobs(self):
        fixture=Path(__file__).resolve().parents[2]/"examples/contracts/orbit-v1.json"
        data=json.loads(fixture.read_bytes())
        data["budget_id"]=EXTENDED_BUDGET_ID
        data["mode"]="private"
        with self.assertRaises(ValidationError):validate(json.dumps(data).encode())
