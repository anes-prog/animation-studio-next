"""N04.02: actual PCM fixtures, strict timing, integer grid and actual RunStore reuse."""
import copy
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
import wave
from animation_studio.timeline.align import predicted_from_map,validated_speech,group_phonemes
from animation_studio.timeline.compile import compile_timeline,nearest,ceil_frame,checkpoint_specs
from animation_studio.runtime.manifest import digest,encode
from animation_studio.runtime.store import RunStore

def fixture(root,sid="first",ids=("w1","w2"),count=6400,pcm=42):
    p=root/(sid+".wav")
    with wave.open(str(p),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(48000);w.writeframes(pcm.to_bytes(2,"little",signed=True)*count)
    text="One one."
    raw=[{"phoneme":"w","start_seconds":0.0,"end_seconds":0.01},{"phoneme":"ʌ","start_seconds":0.01,"end_seconds":0.02},
         {"phoneme":"n","start_seconds":0.02,"end_seconds":0.03},{"phoneme":" ","start_seconds":0.03,"end_seconds":0.04},
         {"phoneme":"w","start_seconds":0.04,"end_seconds":0.05},{"phoneme":"ʌ","start_seconds":0.05,"end_seconds":0.06},
         {"phoneme":"n","start_seconds":0.06,"end_seconds":0.07},{"phoneme":".","start_seconds":0.07,"end_seconds":0.07}]
    m={"segment_id":sid,"text":text,"text_sha256":digest(text.encode()),"word_ids":list(ids),"resampled":{"sha256":digest(p.read_bytes()),"sample_rate":48000,"sample_count":count},"raw_model_phonemes":raw}
    x={"audio_sha256":m["resampled"]["sha256"],"text_sha256":m["text_sha256"],"phoneme_sha256":digest(encode(raw)),
       "words":[{"word_id":i,"word":w,"phonemes":"wʌn"} for i,w in zip(ids,("One","one"))]}
    return p,m,x

def anchor(w,edge="start",offset=0):
    return {"word_id":w,"edge":edge,"offset_samples":offset}
def scene(s,e=None):
    return {"scene_id":s.segment_id,"speech":s,"events":e or []}
def event(a,b):
    return {"id":"motion","start":a,"end":b}
IDENTITY=dict(schema_sha256="1"*64,engine_commit="2"*40,profile_lock_sha256="3"*64,settings_sha256="4"*64,seed=42)

class TimelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.p,self.m,self.x=fixture(self.root)
        self.s=predicted_from_map(self.p,self.m,self.x)
    def test_repeated_word_ids_and_real_predictions(self):
        self.assertEqual([w.word_id for w in self.s.intervals],["w1","w2"])
        self.assertEqual([w.start_sample for w in self.s.intervals],[0,1920])
        self.assertTrue(all(w.method=="predicted" and w.confidence is None for w in self.s.intervals))
        t=compile_timeline([scene(self.s,[event(anchor("w2"),anchor("w2","end"))])])
        self.assertEqual(t["scenes"][0]["local"]["events"][0]["start_frame"],1)
    def test_mismatched_audio_rejected(self):
        self.p.write_bytes(self.p.read_bytes()+b"x")
        with self.assertRaisesRegex(ValueError,"AUDIO_HASH_MISMATCH"):predicted_from_map(self.p,self.m,self.x)
    def test_wrong_lexical_map_rejected(self):
        self.x["words"][1]["phonemes"]="bad"
        with self.assertRaisesRegex(ValueError,"LEXICAL_MAP_MISMATCH"):predicted_from_map(self.p,self.m,self.x)
    def test_missing_words_and_overlapping_phonemes(self):
        self.x["words"].pop()
        with self.assertRaisesRegex(ValueError,"UNRESOLVED_WORD_GROUPS"):predicted_from_map(self.p,self.m,self.x)
        raw=copy.deepcopy(self.m["raw_model_phonemes"]);raw[1]["start_seconds"]=0
        with self.assertRaisesRegex(ValueError,"PHONEME_BOUNDS"):group_phonemes(raw,6400)
    def test_aligned_input_requires_provenance_and_exact_order(self):
        i=[{"word_id":w.word_id,"start_sample":w.start_sample,"end_sample":w.end_sample,"method":"aligned","confidence":0.9} for w in self.s.intervals]
        t={"audio_sha256":self.s.audio_sha256,"text_sha256":self.m["text_sha256"],"word_intervals":i,"source_kind":"independent_alignment","source_sha256":"a"*64}
        self.assertEqual(validated_speech(self.p,self.m,t).intervals[0].method,"aligned")
        i[1]["start_sample"]=100
        with self.assertRaisesRegex(ValueError,"WORD_INTERVAL_BOUNDS"):validated_speech(self.p,self.m,t)
    def test_integer_grid_and_only_final_pad(self):
        s=predicted_from_map(*fixture(self.root,"second",("w3","w4"),6501))
        t=compile_timeline([scene(self.s),scene(s)])
        self.assertEqual((nearest(799),nearest(800),ceil_frame(1601)),(0,1,2))
        self.assertEqual(t["sample_count"],12901)
        self.assertEqual(t["duration_frames"],9)
        self.assertEqual(t["final_silence_samples"],1499)
        a,b=t["scenes"];self.assertEqual(a["end_frame"],b["start_frame"])
        self.assertEqual(a["end_sample"],b["start_sample"])
    def test_unknown_word_and_collapsed_event(self):
        with self.assertRaisesRegex(ValueError,"UNKNOWN_WORD_ANCHOR"):compile_timeline([scene(self.s,[event(anchor("wrong"),anchor("w2","end"))])])
        with self.assertRaisesRegex(ValueError,"EVENT_FRAME_SPAN"):compile_timeline([scene(self.s,[event(anchor("w1"),anchor("w1",offset=1))])])
        with self.assertRaisesRegex(ValueError,"ANCHOR_OUT_OF_SCENE"):compile_timeline([scene(self.s,[event(anchor("w1",offset=-1),anchor("w2","end"))])])
    def test_duplicate_global_id(self):
        s=predicted_from_map(*fixture(self.root,"second",("w1","w4")))
        with self.assertRaisesRegex(ValueError,"DUPLICATE_GLOBAL_WORD_ID"):compile_timeline([scene(self.s),scene(s)])
    def test_actual_checkpoint_invalidation_is_local(self):
        s=predicted_from_map(*fixture(self.root,"second",("w3","w4")))
        t=compile_timeline([scene(self.s),scene(s)])
        visual={"first":"a"*64,"second":"b"*64}
        before=checkpoint_specs(t,visual,**IDENTITY)
        # Actual second waveform stays unchanged; replace first WAV with new bytes, same duration.
        altered=predicted_from_map(*fixture(self.root,"first",("w1","w2"),pcm=43))
        after=checkpoint_specs(compile_timeline([scene(altered),scene(s)]),visual,**IDENTITY)
        self.assertNotEqual(self.s.audio_sha256,altered.audio_sha256)
        with RunStore(self.root,"timeline_test",create=True) as store:
            store.reconcile(before)
            for spec in before:
                store.start(spec.id);store.commit(spec.id,{"result":spec.input_sha256.encode()})
            changes=store.reconcile(after)
            self.assertEqual(set(changes["reused"]),{"audio_second","timeline_second","render_second","quality_second"})
            self.assertEqual(store.verify()["succeeded"],4)
    def test_boundary_phase_change_not_silently_reused(self):
        s=predicted_from_map(*fixture(self.root,"second",("w3","w4"),6501))
        t1=compile_timeline([scene(self.s),scene(s)])
        altered=predicted_from_map(*fixture(self.root,"first",("w1","w2"),7200))
        t2=compile_timeline([scene(altered),scene(s)])
        self.assertNotEqual(t1["scenes"][1]["local"]["duration_frames"],t2["scenes"][1]["local"]["duration_frames"])
