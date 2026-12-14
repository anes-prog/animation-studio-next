"""Regression: extension does not loosen the frozen v1 pilot contract."""
import json
import unittest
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
