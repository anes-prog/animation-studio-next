import unittest
from animation_studio.audio.tts import validate_segment,predicted_intervals
class TTSTests(unittest.TestCase):
    def test_repeat_ids(self):
        s={"segment_id":"s","text":"One turn, one wave.","word_ids":["a","b","c","d"]}
        self.assertEqual(validate_segment(s),["One","turn","one","wave"])
        tokens=[{"text":w,"start_ts":i*.1,"end_ts":(i+1)*.1} for i,w in enumerate(["One","turn","one","wave"])]
        a,u=predicted_intervals(validate_segment(s),s["word_ids"],tokens,24000)
        self.assertEqual([x["word_id"] for x in a],s["word_ids"])
        self.assertEqual(a[2]["start_sample"],9600)
        self.assertEqual(u,[])
    def test_mismatch_unknown_not_invented(self):
        self.assertEqual(predicted_intervals(["one","two"],["a","b"],[{"text":"one"}],24000),([],["a","b"]))
    def test_bad_interval_unknown(self):
        t=[{"text":"one","start_ts":0,"end_ts":.2},{"text":"two","start_ts":.1,"end_ts":.3}]
        a,u=predicted_intervals(["one","two"],["a","b"],t,24000)
        self.assertEqual(len(a),1);self.assertEqual(u,["b"])
    def test_duplicate_word_ids(self):
        with self.assertRaises(ValueError):validate_segment({"segment_id":"s","text":"one one","word_ids":["a","a"]})
    def test_markup_rejected(self):
        with self.assertRaises(ValueError):validate_segment({"segment_id":"s","text":"<speak>one</speak>","word_ids":["a"]})
