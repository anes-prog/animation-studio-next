import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from animation_studio.runtime.integration import read_bundle
from animation_studio.media.probe import MediaError

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location("integrated_fixture",ROOT/"examples/pilots/integrated/make_fixture.py")
fixture=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(fixture)
REV="a"*40


@unittest.skipUnless(fixture.FONT.is_file(),"fixture Linux font missing")
class IntegrationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.root=Path(cls.tmp.name)/"bundle"
        fixture.make(cls.root,REV)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_generic_distinct_jobs_and_exact_audio_grid(self):
        jobs,wav,pad,identity=read_bundle(self.root/"bundle.json",REV)
        self.assertEqual(len(jobs),4)
        self.assertEqual(sum(j.total_frames for _,j,_,_ in jobs),1920)
        self.assertEqual(len(set(j.sha256 for _,j,_,_ in jobs)),4)
        self.assertEqual(pad,0)
        self.assertEqual(len(identity),64)
        self.assertTrue(wav.is_file())

    def mutate(self,fn):
        d=json.loads((self.root/"bundle.json").read_text())
        fn(d)
        p=self.root/"mutated.json";fixture.save(p,d)
        return p

    def test_wrong_revision_and_private_scope(self):
        with self.assertRaises(MediaError):
            read_bundle(self.root/"bundle.json","b"*40)
        with self.assertRaises(MediaError):
            read_bundle(self.mutate(lambda d:d.update(scope="private")),REV)

    def test_duplicate_scene(self):
        with self.assertRaises(MediaError):
            read_bundle(self.mutate(lambda d:d["scenes"].__setitem__(1,d["scenes"][0])),REV)

    def test_wrong_hash_and_traversal(self):
        for key,value in (("sha256","0"*64),("file","../translation.json")):
            with self.subTest(key=key),self.assertRaises(MediaError):
                read_bundle(self.mutate(lambda d:d["scenes"][0].update({key:value})),REV)

    def test_duration_and_unbound_oracle(self):
        with self.assertRaises(MediaError):
            read_bundle(self.mutate(lambda d:d["scenes"].pop()),REV)
        with self.assertRaises(MediaError):
            read_bundle(self.mutate(lambda d:d["scenes"][0]["oracle"].update(object_id="other")),REV)

    def test_no_unreviewed_audio_kind(self):
        with self.assertRaises(MediaError):
            read_bundle(self.mutate(lambda d:d["audio"].update(kind="narration")),REV)


if __name__=="__main__":
    unittest.main()
