import unittest
from pathlib import Path
from animation_studio.captions.layout import phrase_cues,wrap,FontMeasure,MAX_WIDTH,tokens

from animation_studio.runtime.narrated_handoff import valid_phrase_samples

class PhraseAudioGridTests(unittest.TestCase):
    def test_recorded_long_phrases_and_hard_bounds(self):
        for n in (24000,216000,228318,232414,240000):
            self.assertTrue(valid_phrase_samples(n,n))
        for n in (23999,240001,True,228318.0):
            self.assertFalse(valid_phrase_samples(n,n))
        self.assertFalse(valid_phrase_samples(228318,228317))

class PhraseCueTests(unittest.TestCase):
    def setUp(self):
        self.measure=FontMeasure(Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")).width
    def test_real_long_phrase(self):
        text="This perpendicular alignment alters heading without altering speed."
        ids=[f"w{i}" for i in range(len(tokens(text)))]
        self.assertIsNone(wrap(tokens(text),self.measure))
        cues=phrase_cues(text,ids,self.measure,12,137,139)
        self.assertGreater(len(cues),1)
        self.assertEqual([w for c in cues for w in c["word_ids"]],ids)
        self.assertEqual(" ".join(s for c in cues for s in c["lines"]),text)
        self.assertTrue(all(len(c["lines"])<=2 and c["max_width_px"]<=MAX_WIDTH and c["chars_per_second"]<=22 for c in cues))
        self.assertTrue(all(a["end_frame"]==b["start_frame"] for a,b in zip(cues,cues[1:])))
        self.assertEqual((cues[0]["start_frame"],cues[-1]["end_frame"]),(12,139))
        self.assertTrue(all(c["timing_method"]=="estimated_character_weight_within_phrase" for c in cues))
    def test_long_recorded_phrase_uses_bounded_subcues(self):
        for text,n in (
            ("This ideal example ignores losses, backlash, and tooth flexibility.",228318),
            ("Equal time intervals correspond to equal horizontal travel distances.",232414),
        ):
            ids=[f"w{i}" for i in range(len(tokens(text)))]
            end=(n+800)//1600
            cues=phrase_cues(text,ids,self.measure,0,end,end+2)
            self.assertGreater(len(cues),1)
            self.assertEqual([w for c in cues for w in c["word_ids"]],ids)
            self.assertEqual(cues[-1]["end_frame"],end+2)
            self.assertTrue(all(c["end_frame"]-c["start_frame"]<=135 for c in cues))
    def test_short_phrase_is_unchanged(self):
        c=phrase_cues("A moving point.",["a","b","c"],self.measure,0,60,63)
        self.assertEqual(len(c),1)
        self.assertEqual(c[0]["timing_method"],"phrase_boundary")
    def test_too_fast_and_unfit_still_fail(self):
        for text in ("A long sentence with too little time.","W"*100):
            ids=[str(i) for i in range(len(tokens(text)))]
            with self.assertRaises(Exception):
                phrase_cues(text,ids,self.measure,0,2,2)
    def test_invalid_word_ids_rejected(self):
        with self.assertRaises(Exception):
            phrase_cues("Two words.",["a","a"],self.measure,0,60,60)

if __name__=="__main__":unittest.main()
