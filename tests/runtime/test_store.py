"""N01.04: local synthetic checkpoints, actual subprocess crash and contention."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from animation_studio.runtime.store import RunStore
from animation_studio.runtime.manifest import NodeSpec, digest, node_input_digest, encode
from animation_studio.runtime.locks import StoreError

def spec(name, value, deps=()):
    return NodeSpec(name,digest(value.encode()),deps)

PLAN=(spec("scene_a","a"),spec("scene_b","b"),
      spec("quality_a","qa",("scene_a",)),spec("quality_b","qb",("scene_b",)),
      spec("assemble","assembly",("quality_a","quality_b")))

def finish(store,name,value):
    store.start(name)
    return store.commit(name,{"result":value})

def child(root, code):
    env={k:v for k,v in os.environ.items() if k in ("PATH","HOME","SYSTEMROOT","WINDIR","TEMP","TMP")}
    return subprocess.run([sys.executable,"-c",code,str(root)],env=env,
                          capture_output=True,timeout=15)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)

    def create(self):
        return RunStore(self.root,"test",create=True)

    def opened(self):
        return RunStore(self.root,"test")

    def test_create_unique_and_no_overwrite(self):
        with self.create() as s:
            first=s.snapshot()["run_id"]
        with self.assertRaises(StoreError) as e:
            with self.create():
                pass
        self.assertEqual(e.exception.code,8)
        with self.opened() as s:
            self.assertEqual(first,s.snapshot()["run_id"])
        with RunStore(self.root,"other",create=True) as s:
            self.assertNotEqual(first,s.snapshot()["run_id"])

    def test_dag_reuse_and_only_changed_descendants(self):
        with self.create() as s:
            s.reconcile(PLAN)
            for n in ("scene_a","scene_b","quality_a","quality_b","assemble"):
                finish(s,n,n.encode())
            first=s.snapshot()
            path=s.output_path("scene_b","result")
        with self.opened() as s:
            self.assertEqual(set(s.reconcile(PLAN)["reused"]),{n.id for n in PLAN})
            updated=(spec("scene_a","changed"),*PLAN[1:])
            changes=s.reconcile(updated)
            self.assertEqual(set(changes["reused"]),{"scene_b","quality_b"})
            self.assertEqual(set(changes["invalidated"]),{"scene_a","quality_a","assemble"})
            self.assertEqual(s.snapshot()["nodes"]["scene_b"],first["nodes"]["scene_b"])
            self.assertEqual(s.output_path("scene_b","result"),path)
            finish(s,"scene_a",b"scene_a") # same bytes, changed input identity
            finish(s,"quality_a",b"quality_a")
            finish(s,"assemble",b"assemble")
            self.assertEqual(s.verify()["succeeded"],5)

    def test_deterministic_order_and_dep_fingerprint(self):
        with self.create() as s:
            s.reconcile(PLAN)
            first=s.snapshot()
            s.reconcile(tuple(reversed(PLAN)))
            self.assertEqual(first,s.snapshot())
            finish(s,"scene_a",b"a")
            finish(s,"scene_b",b"b")
            finish(s,"quality_a",b"qa")
            self.assertEqual(s.verify()["succeeded"],3)

    def test_hash_includes_version_seed_and_settings(self):
        args=dict(normalized_input_sha256="1"*64,schema_sha256="2"*64,
                  engine_commit="a"*40,profile_lock_sha256="3"*64,settings_sha256="4"*64,seed=1)
        first=node_input_digest(**args)
        for key,value in (("seed",2),("engine_commit","b"*40),("settings_sha256","5"*64),
                          ("profile_lock_sha256","6"*64),("schema_sha256","7"*64)):
            self.assertNotEqual(first,node_input_digest(**dict(args,**{key:value})))

    def test_cycle_and_missing_dependencies(self):
        with self.create() as s:
            for plan in ((spec("a","a",("b",)),spec("b","b",("a",))),
                         (spec("a","a",("missing",)),),(spec("a","a"),spec("a","b"))):
                with self.assertRaises(StoreError):
                    s.reconcile(plan)
            self.assertEqual(s.snapshot()["nodes"],{})

    def test_upstream_and_one_running(self):
        with self.create() as s:
            s.reconcile(PLAN)
            with self.assertRaises(StoreError):
                s.start("quality_a")
            s.start("scene_a")
            with self.assertRaises(StoreError):
                s.start("scene_b")
            s.finish_failure("scene_a")
            with self.assertRaises(StoreError):
                s.start("scene_a")
            s.start("scene_a",retry_local=True)
            s.commit("scene_a",{"result":b"a"})

    def test_cancel_preserved_and_explicit_retry(self):
        with self.create() as s:
            s.reconcile(PLAN)
            s.start("scene_a")
            s.finish_failure("scene_a",canceled=True)
        with self.opened() as s:
            self.assertEqual(s.recover(),())
            s.reconcile(PLAN)
            self.assertEqual(s.snapshot()["nodes"]["scene_a"]["state"],"canceled")
            with self.assertRaises(StoreError):
                s.start("scene_a")
            s.start("scene_a",retry_local=True)
            s.commit("scene_a",{"result":b"a"})

    def test_actual_process_lock_contention(self):
        code="""
import sys
from animation_studio.runtime.store import RunStore
from animation_studio.runtime.locks import StoreError
try:
    with RunStore(sys.argv[1],'test'):
        pass
except StoreError as e:
    sys.exit(e.code)
"""
        with self.create() as s:
            self.assertEqual(child(self.root,code).returncode,8)
        self.assertEqual(child(self.root,code).returncode,0)

    def test_actual_process_crash_before_manifest_replace(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_b",b"verified")
        code="""
import sys,os
from animation_studio.runtime import store
with store.RunStore(sys.argv[1],'test') as s:
    s.start('scene_a')
    original=store.os.replace
    def crash(src,dst):
        if dst.name=='manifest.json':
            os._exit(73)
        return original(src,dst)
    store.os.replace=crash
    s.commit('scene_a',{'result':b'uncommitted'})
"""
        r=child(self.root,code)
        self.assertEqual(r.returncode,73,r.stderr.decode())
        with self.opened() as s:
            self.assertEqual(s.snapshot()["nodes"]["scene_a"]["state"],"running")
            self.assertEqual(s.verify()["succeeded"],1)
            self.assertEqual(s.recover(),("scene_a",))
            self.assertEqual(s.snapshot()["nodes"]["scene_a"]["reason"],"INTERRUPTED")
            self.assertEqual(s.output_path("scene_b","result").read_bytes(),b"verified")
            self.assertTrue((s.objects/digest(b"uncommitted")).exists())
            self.assertTrue(any(s.directory.glob(".stage-*")))
            with self.assertRaises(StoreError):
                s.start("scene_a")
            s.start("scene_a",retry_local=True)
            s.commit("scene_a",{"result":b"uncommitted"})

    def test_corrupt_same_size_artifact_rejected(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_a",b"good")
            s.output_path("scene_a","result").write_bytes(b"evil")
            with self.assertRaises(StoreError) as e:
                s.reconcile(PLAN)
            self.assertEqual(e.exception.reason,"ARTIFACT_HASH_MISMATCH")
        with self.assertRaises(StoreError):
            with self.opened():
                pass

    def test_missing_artifact_rejected(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_a",b"a")
            s.output_path("scene_a","result").unlink()
            with self.assertRaises(StoreError) as e:
                s.verify()
            self.assertEqual(e.exception.reason,"ARTIFACT_MISSING_OR_UNREADABLE")

    def test_manifest_fingerprint_tampering(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_a",b"a")
            m=s.snapshot()
            m["nodes"]["scene_a"]["fingerprint"]="0"*64
            s.manifest.write_bytes(encode(m))
        with self.assertRaises(StoreError) as e:
            with self.opened():
                pass
        self.assertEqual(e.exception.reason,"CHECKPOINT_FINGERPRINT_MISMATCH")

    def test_uninitialized_directory_not_modified(self):
        folder=self.root/"job-test"
        folder.mkdir()
        (folder/"personal.txt").write_text("keep")
        with self.assertRaises(StoreError):
            with self.opened():
                pass
        self.assertEqual([p.name for p in folder.iterdir()],["personal.txt"])

    def test_path_names_and_closed_store(self):
        with self.assertRaises(StoreError):
            RunStore(self.root,"../escape")
        s=self.create()
        with s:
            s.reconcile(PLAN)
            s.start("scene_a")
            with self.assertRaises(StoreError):
                s.commit("scene_a",{"../evil":b"x"})
        with self.assertRaises(StoreError):
            s.snapshot()

    def test_symlink_artifact_rejected(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_a",b"a")
            p=s.output_path("scene_a","result")
            other=self.root/"outside"
            other.write_bytes(b"a")
            p.unlink()
            try:
                p.symlink_to(other)
            except (OSError,NotImplementedError):
                self.skipTest("symlink creation unavailable on this OS")
            with self.assertRaises(StoreError) as e:
                s.verify()
            self.assertEqual(e.exception.reason,"UNSAFE_OWNED_PATH")

    def test_identical_bytes_deduplicated_and_orphans_retained(self):
        with self.create() as s:
            s.reconcile(PLAN)
            finish(s,"scene_a",b"same")
            finish(s,"scene_b",b"same")
            self.assertEqual(s.output_path("scene_a","result"),s.output_path("scene_b","result"))
            s.reconcile((spec("scene_a","changed"),))
            self.assertTrue((s.objects/digest(b"same")).exists())
            self.assertEqual(len(list(s.objects.iterdir())),1)


if __name__=="__main__":
    unittest.main()
