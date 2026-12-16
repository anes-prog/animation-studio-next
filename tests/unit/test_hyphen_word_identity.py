import unittest
from animation_studio.audio.tts import validate_segment,predicted_intervals
from animation_studio.captions.layout import tokens

class HyphenIdentityTests(unittest.TestCase):
    def test_whitespace_identity_and_original_punctuation(self):
        text="A well-known example, with a student's self-contained proof."
        ids=[f"w{i}" for i in range(len(text.split()))]
        segment={"segment_id":"seg_test","text":text,"word_ids":ids}
        self.assertEqual(validate_segment(segment),["A","well-known","example","with","a","student's","self-contained","proof"])
        self.assertEqual(" ".join(tokens(text)),text)
        self.assertEqual(len(tokens(text)),len(ids))
        self.assertEqual(segment["text"],text)

    def test_split_phoneme_token_does_not_invent_alignment(self):
        a,u=predicted_intervals(["well-known"],["w0"],[
            {"text":"well","start_ts":0,"end_ts":.1},
            {"text":"known","start_ts":.1,"end_ts":.2}],24000)
        self.assertEqual(a,[]);self.assertEqual(u,["w0"])

    def test_wrong_ids_still_rejected(self):
        with self.assertRaisesRegex(ValueError,"WORD_IDS_MISMATCH"):
            validate_segment({"segment_id":"seg_test","text":"well-known","word_ids":["w0","w1"]})
