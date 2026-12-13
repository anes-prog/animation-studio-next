import tempfile
import unittest
from pathlib import Path
from animation_studio.runtime.batch import prepare_store
from animation_studio.runtime.manifest import NodeSpec,digest
from animation_studio.runtime.store import RunStore
from animation_studio.media.probe import MediaError

class BatchRecoveryTests(unittest.TestCase):
    def test_interrupted_recovery_and_immutable_identity(self):
        h=lambda s:digest(s.encode())
        plan=(NodeSpec("render-a",h("a")),NodeSpec("render-b",h("b")),
              NodeSpec("assemble",h("final"),("render-a","render-b")))
        with tempfile.TemporaryDirectory() as tmp:
            with RunStore(tmp,"batch",create=True) as st:
                prepare_store(st,plan,resume=False,retry_interrupted=False)
                st.start("render-a");st.commit("render-a",{"video":b"first-scene"})
                st.start("render-b") # simulate crash after durable running marker
            with RunStore(tmp,"batch") as st:
                with self.assertRaisesRegex(MediaError,"INTERRUPTED_WORK_REQUIRES_RECONCILIATION"):
                    prepare_store(st,plan,resume=True,retry_interrupted=False)
                rec=prepare_store(st,plan,resume=True,retry_interrupted=True)
                self.assertEqual(rec["reused"],("render-a",))
                self.assertEqual(st.output_path("render-a","video").read_bytes(),b"first-scene")
                self.assertEqual(st.snapshot()["nodes"]["render-b"]["state"],"failed")
                st.start("render-b",retry_local=True);st.commit("render-b",{"video":b"second"})
                with self.assertRaisesRegex(MediaError,"BATCH_IDENTITY_CHANGED"):
                    prepare_store(st,(NodeSpec("render-a",h("modified")),*plan[1:]),resume=True,retry_interrupted=False)

    def test_corrupt_checkpoint_rejected_on_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            with RunStore(tmp,"batch",create=True) as st:
                st.reconcile((NodeSpec("render-a",digest(b"a")),))
                st.start("render-a");st.commit("render-a",{"video":b"first"})
                p=st.output_path("render-a","video")
            p.write_bytes(b"other")
            with self.assertRaisesRegex(Exception,"ARTIFACT_HASH_MISMATCH"):
                with RunStore(tmp,"batch"):pass

if __name__=="__main__":unittest.main()
