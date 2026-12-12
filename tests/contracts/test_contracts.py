"""Structural and semantic candidate checks; local registry never fetches remote refs."""
import copy
import json
import pathlib
import sys
import unittest
from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"src"))
from animation_studio.contracts.semantic import ContractError, load_strict, validate_scene, validate_job

SCHEMAS={p.name.split(".")[0]:json.loads(p.read_text()) for p in (ROOT/"schemas/v1").glob("*.schema.json")}
REGISTRY=Registry().with_resources((s["$id"],Resource.from_contents(s)) for s in SCHEMAS.values())

def fixture(name):
    return json.loads((ROOT/"examples/contracts"/(name+".json")).read_text())

def check(kind,data):
    Draft202012Validator(SCHEMAS[kind],registry=REGISTRY).validate(data)
    if kind=="scene": return validate_scene(data)
    if kind=="job": return validate_job(data)

class Contracts(unittest.TestCase):
    def test_schema_meta_validation(self):
        self.assertEqual(len(SCHEMAS),6)
        for schema in SCHEMAS.values(): Draft202012Validator.check_schema(schema)
    def test_two_different_scenes(self):
        for name in ("orbit","morph"): self.assertEqual(check("scene",fixture(name)).duration_frames,450)
    def test_job(self):
        self.assertEqual(len(check("job",fixture("job"))),1)
    def test_strict_duplicate(self):
        with self.assertRaises(ContractError): load_strict(b'{"x":1,"x":2}')
    def test_strict_nonfinite(self):
        for data in (b'{"x":NaN}',b'{"x":1e999}'):
            with self.assertRaises(ContractError): load_strict(data)
    def test_unknown_field(self):
        s=fixture("orbit");s["shell"]="echo no"
        with self.assertRaises(ValidationError): check("scene",s)
    def test_unknown_ref(self):
        s=fixture("orbit");s["relations"][0]["center"]="missing"
        with self.assertRaises(ContractError): check("scene",s)
    def test_bad_interval(self):
        s=fixture("orbit");s["events"][0]["start_frame"]=450
        with self.assertRaises(ContractError): check("scene",s)
    def test_conflicting_writes(self):
        s=fixture("orbit");e=copy.deepcopy(s["events"][0]);e["id"]="duplicate_write";s["events"].append(e)
        with self.assertRaises(ContractError): check("scene",s)
    def test_cycle(self):
        s=fixture("orbit");s["relations"].append({"type":"orbit","child":"center","center":"planet","angle_var":"theta","radius":1})
        with self.assertRaises(ContractError): check("scene",s)
    def test_wrong_version(self):
        s=fixture("orbit");s["schema_version"]="2.0"
        with self.assertRaises(ValidationError): check("scene",s)
    def test_wrong_aspect(self):
        j=fixture("job");j["video"]["height"]=1920
        with self.assertRaises(ContractError): check("job",j)
    def test_unknown_op(self):
        s=fixture("orbit");s["events"][0]["op"]="execute"
        with self.assertRaises(ValidationError): check("scene",s)
    def test_path_traversal(self):
        asset={"schema_version":"1.0","asset_id":"bad","relative_path":"../escape.png","media_type":"image/png","byte_count":1,"sha256":"a"*64,"source":"synthetic","license_id":"MIT","license_ref":"local","creator":"test","allowed_use":"development","review_status":"pending","approval_evidence_id":None}
        with self.assertRaises(ValidationError): check("asset",asset)

if __name__=="__main__": unittest.main()
