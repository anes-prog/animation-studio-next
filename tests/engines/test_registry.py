"""N01.03: deterministic selection, deny-by-default and resource preflight."""
from dataclasses import replace
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from animation_studio.engines.registry import MATH_2D, MATH_2D_EXTENDED, registry
from animation_studio.engines.preflight import Inventory, inspect, preflight, lock_digest
from animation_studio.engines.selector import select
from animation_studio.contracts.semantic import ValidationError
from animation_studio import cli

ROOT=Path(__file__).resolve().parents[2]
LOCK=ROOT/"profiles/math-2d/uv.lock"
FIXTURE=ROOT/"examples/contracts/orbit-v1.json"


def job():
    data=json.loads(FIXTURE.read_bytes())
    data["budget_id"]=MATH_2D.budget_id
    return data


def raw(data):
    return json.dumps(data).encode()


def inventory(profile=MATH_2D):
    return Inventory(profile.platform,profile.architecture,profile.python,4,
                     4*1024**3,8*1024**3,profile.lock_sha256,profile.packages,
                     tuple((n,True) for n in profile.executables))


class RegistryTests(unittest.TestCase):
    def reject(self,data,code,reason,inv=None,**kwargs):
        with self.assertRaises(ValidationError) as exc:
            select(raw(data),{MATH_2D.id:inventory() if inv is None else inv},**kwargs)
        self.assertEqual(exc.exception.code,code)
        self.assertEqual(exc.exception.reason,reason)

    def test_no_production_profiles(self):
        self.assertEqual([p.id for p in registry()],["math-2d","math-2d-extended"])
        self.assertTrue(all(p.status=="candidate" for p in registry()))
        self.reject(job(),3,"PROFILE_NOT_APPROVED")

    def test_extended_candidate_requires_explicit_budget_and_inventory(self):
        data=job()
        data["budget_id"]=MATH_2D_EXTENDED.budget_id
        data["scenes"][0]["duration_frames"]=616
        with self.assertRaises(ValidationError) as exc:
            select(raw(data),{MATH_2D_EXTENDED.id:inventory(MATH_2D_EXTENDED)})
        self.assertEqual(exc.exception.reason,"PROFILE_NOT_APPROVED")
        with self.assertRaises(ValidationError) as exc:
            select(raw(data),{MATH_2D.id:inventory()},development_probe=True)
        self.assertEqual(exc.exception.reason,"INVENTORY_MISSING")
        chosen=select(raw(data),{MATH_2D_EXTENDED.id:inventory(MATH_2D_EXTENDED)},development_probe=True)
        self.assertEqual(chosen.profiles,(MATH_2D_EXTENDED.id,))
        self.assertFalse(chosen.render_ready)

    def test_explicit_candidate_is_deterministic_not_ready(self):
        first=select(raw(job()),{"math-2d":inventory()},development_probe=True)
        second=select(raw(job()),{"math-2d":inventory()},development_probe=True)
        self.assertEqual(first,second)
        self.assertEqual(first.profiles,("math-2d",))
        self.assertEqual(first.adapters,("manim_ce",))
        self.assertFalse(first.render_ready)

    def test_legacy_budget_not_executable(self):
        self.reject(json.loads(FIXTURE.read_bytes()),5,"LEGACY_FIXTURE_NOT_EXECUTABLE",development_probe=True)

    def test_narrated_metadata_not_renderable(self):
        data=json.loads((FIXTURE.parent/"narrated-v1.json").read_bytes())
        data["budget_id"]=MATH_2D.budget_id
        self.reject(data,3,"ASSET_OR_AUDIO_PROBE_UNSUPPORTED",development_probe=True)

    def test_missing_inventory(self):
        with self.assertRaises(ValidationError) as exc:
            select(raw(job()),{},development_probe=True)
        self.assertEqual(exc.exception.reason,"INVENTORY_MISSING")

    def test_platform_and_python(self):
        self.reject(job(),3,"UNSUPPORTED_PLATFORM",replace(inventory(),platform="Windows"),development_probe=True)
        self.reject(job(),4,"PYTHON_VERSION_MISMATCH",replace(inventory(),python=(3,13)),development_probe=True)

    def test_lock_bytes(self):
        self.assertEqual(lock_digest(LOCK),MATH_2D.lock_sha256)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"modified.lock"
            path.write_bytes(LOCK.read_bytes()+b"\n")
            self.reject(job(),4,"LOCK_MISSING_OR_MISMATCH",replace(inventory(),lock_sha256=lock_digest(path)),development_probe=True)

    def test_dependency_mismatch(self):
        self.reject(job(),4,"PACKAGE_VERSION_MANIM",replace(inventory(),packages=tuple((n,None if n=="manim" else v) for n,v in MATH_2D.packages)),development_probe=True)
        self.reject(job(),4,"EXECUTABLE_MISSING_FFMPEG",replace(inventory(),executables=(("ffmpeg",False),("ffprobe",True))),development_probe=True)

    def test_resource_limits(self):
        for field,value,reason in (("cpu_threads",1,"CPU_UNKNOWN_OR_INSUFFICIENT"),
                                  ("available_memory_bytes",1,"MEMORY_UNKNOWN_OR_INSUFFICIENT"),
                                  ("free_scratch_bytes",None,"SCRATCH_UNKNOWN_OR_INSUFFICIENT")):
            with self.subTest(field=field):
                self.reject(job(),5,reason,replace(inventory(),**{field:value}),development_probe=True)

    def test_exact_capacity_boundary(self):
        self.assertEqual(preflight(MATH_2D,replace(inventory(),cpu_threads=2,available_memory_bytes=3*1024**3,free_scratch_bytes=6*1024**3)),())

    def test_unsupported_camera_and_composition(self):
        data=job()
        scene=data["scenes"][0]
        scene["camera"]={"type":"animated"}
        scene["required_capabilities"].append("camera")
        self.reject(data,3,"UNSUPPORTED_COMBINATION",development_probe=True)
        data=job()
        scene=data["scenes"][0]
        scene["events"].append(dict(id="scale_center",op="scale",target_id="center",start_frame=0,end_frame=450,params={"from":1,"to":2},easing="linear"))
        self.reject(data,3,"UNSUPPORTED_COMBINATION",development_probe=True)

    def test_missing_capability(self):
        profile=replace(MATH_2D,capabilities=frozenset(("geometry",)))
        self.reject(job(),3,"NO_CAPABILITY_PROFILE",development_probe=True,profiles=[profile])

    def test_priority_then_id_and_no_fallback(self):
        a=replace(MATH_2D,id="a")
        b=replace(MATH_2D,id="b")
        result=select(raw(job()),{"a":inventory(a),"b":inventory(b)},development_probe=True,profiles=[b,a])
        self.assertEqual(result.profiles,("a",))
        with self.assertRaises(ValidationError) as exc:
            select(raw(job()),{"a":replace(inventory(a),lock_sha256=None),"b":inventory(b)},development_probe=True,profiles=[b,a])
        self.assertEqual(exc.exception.reason,"LOCK_MISSING_OR_MISMATCH")

    def test_real_inventory_does_not_import_engine(self):
        before=set(sys.modules)
        result=inspect(MATH_2D,lock_file=LOCK,scratch_dir=ROOT)
        self.assertEqual(result.lock_sha256,MATH_2D.lock_sha256)
        self.assertFalse(any(n.split(".")[0] in {"manim","numpy","cairo","manimpango","bpy","pymunk","scipy"} for n in set(sys.modules)-before))

    def test_cli_probe_with_mock_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"job.json"
            path.write_bytes(raw(job()))
            output=io.StringIO()
            with patch("animation_studio.engines.preflight.inspect",return_value=inventory()),contextlib.redirect_stdout(output):
                code=cli.main(["plan",str(path),"--development-probe"])
            result=json.loads(output.getvalue())
            self.assertEqual(code,0)
            self.assertTrue(result["adapter_selected"])
            self.assertFalse(result["render_ready"])

    def test_cli_probe_blocks_with_missing_dependency(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"job.json"
            path.write_bytes(raw(job()))
            output=io.StringIO()
            with patch("animation_studio.engines.preflight.inspect",return_value=replace(inventory(),lock_sha256=None)),contextlib.redirect_stdout(output):
                code=cli.main(["plan",str(path),"--development-probe"])
            self.assertEqual(code,4)
            self.assertEqual(json.loads(output.getvalue())["message"],"LOCK_MISSING_OR_MISMATCH")


if __name__=="__main__":
    unittest.main()
