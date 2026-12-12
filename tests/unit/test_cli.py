"""N01.01 CLI regression; synthetic fixtures only."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from animation_studio import cli

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "examples/contracts/orbit-v1.json"


class CLITests(unittest.TestCase):
    def invoke(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(list(args))
        return code, json.loads(out.getvalue())

    def test_help(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as e:
            cli.main(["--help"])
        self.assertEqual(e.exception.code, 0)
        for command in ("doctor","validate","plan","render","resume","verify"):
            self.assertIn(command, out.getvalue())

    def test_exit_contract(self):
        self.assertEqual([int(v) for v in cli.ExitCode], [0,2,3,4,5,6,7,8,9,10])

    def test_doctor_inventory_only(self):
        code, result = self.invoke("doctor","--profile","math-2d","--json")
        self.assertEqual(code,0)
        self.assertFalse(result["render_ready"])
        self.assertFalse(result["network_enabled"])
        self.assertEqual(result["approved_profiles"],[])

    def test_unknown_profile(self):
        code, result = self.invoke("doctor","--profile","unknown_canary")
        self.assertEqual(code,3)
        self.assertNotIn("unknown_canary",str(result))

    def test_valid_fixture_and_canonical_digest(self):
        code, result = self.invoke("validate",str(FIXTURE))
        self.assertEqual(code,0)
        self.assertEqual(result["total_frames"],450)
        self.assertEqual(result["job_sha256"],"5cae4ab938191ed2ecf1e62af788d1bb2b80f290c6eb4fdac92c153a54de0bc8")
        self.assertFalse(result["render_ready"])

    def test_narrated_fixture(self):
        code, result = self.invoke("validate",str(FIXTURE.with_name("narrated-v1.json")))
        self.assertEqual(code,0)
        self.assertEqual(result["job_sha256"],"e5193f4bb1db30dd7fba08fa0e1f65b4b6c1759037a08e3137196b66884576ba")

    def test_plan_summary_only(self):
        code, result = self.invoke("plan",str(FIXTURE))
        self.assertEqual(code,0)
        self.assertEqual(result["scope"],"read_only_summary_not_execution_plan")
        self.assertFalse(result["adapter_selected"])
        self.assertEqual(result["scenes"][0]["duration_frames"],450)

    def test_invalid_json_and_redaction(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"bad.json"
            p.write_text('{"PRIVATE_CANARY": 1,"PRIVATE_CANARY": 2}')
            code,result=self.invoke("validate",str(p))
            self.assertEqual(code,2)
            self.assertNotIn("PRIVATE_CANARY",str(result))
            self.assertFalse(result["evidence_written"])

    def test_invalid_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.json"
            data=json.loads(FIXTURE.read_bytes())
            data["schema_version"]="2.0"
            p.write_text(json.dumps(data))
            self.assertEqual(self.invoke("validate",str(p))[0],2)

    def test_document_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"big.json"
            p.write_bytes(b" " * 2_000_001)
            self.assertEqual(self.invoke("validate",str(p))[0],2)

    def test_file_path_unicode_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"synthetic é space.json"
            p.write_bytes(FIXTURE.read_bytes())
            self.assertEqual(self.invoke("validate",str(p))[0],0)

    def test_missing_and_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.invoke("validate",str(Path(tmp)/"missing"))[0],2)
            self.assertEqual(self.invoke("validate",tmp)[0],2)

    def test_pending_commands_do_not_create_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)/"not_created"
            for args in (("render",str(FIXTURE),"--work-dir",str(work),"--preview"),
                         ("render",str(FIXTURE),"--work-dir",str(work),"--final"),
                         ("resume",str(work)),("verify",str(work))):
                code,result=self.invoke(*args)
                self.assertEqual(code,3)
                self.assertFalse(result["evidence_written"])
                self.assertFalse(work.exists())

    def test_bad_cli_redacted(self):
        code,result=self.invoke("doctor","--synthetic-secret")
        self.assertEqual(code,2)
        self.assertNotIn("synthetic-secret",str(result))

    def test_internal_error_redacted(self):
        with patch.object(cli,"doctor",side_effect=RuntimeError("PRIVATE_CANARY")):
            code,result=self.invoke("doctor")
        self.assertEqual(code,10)
        self.assertNotIn("PRIVATE_CANARY",str(result))

    def test_cancel(self):
        with patch.object(cli,"doctor",side_effect=KeyboardInterrupt):
            self.assertEqual(self.invoke("doctor")[0],9)

    def test_snapshot_exact(self):
        for path in ("schemas/protocol-v1.schema.json","tools/validate_protocol_v1.py"):
            self.assertEqual((ROOT/path).read_bytes(),
                             (ROOT/"src/animation_studio/_protocol"/path).read_bytes())


if __name__ == "__main__":
    unittest.main()
