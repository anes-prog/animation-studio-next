import unittest
from animation_studio.timeline.align import Speech,WordInterval
from animation_studio.captions.layout import layout,export_srt,export_ass,timestamp,tokens

def speech(text,step=24000):
    words=tokens(text);ids=tuple("w"+str(i) for i in range(len(words)))
    intervals=tuple(WordInterval(w,i*step,(i+1)*step,"predicted",None) for i,w in enumerate(ids))
    return Speech("sample",text,ids,"a"*64,len(ids)*step,intervals,"b"*64)

class CaptionTests(unittest.TestCase):
    def test_repeated_punctuation_coverage(self):
        s=speech("One turn, one wave. Another complete turn.")
        r=layout(s,lambda t:len(t)*26)
        self.assertEqual([w for c in r["cues"] for w in c["word_ids"]],list(s.word_ids))
        self.assertEqual(" ".join(l for c in r["cues"] for l in c["lines"]),s.text)
        self.assertTrue(all(len(c["lines"])<=2 for c in r["cues"]))
        self.assertIn("One turn,",export_srt(r));self.assertIn("Dialogue:",export_ass(r))
    def test_long_word_and_wrapping(self):
        s=speech("Electromagnetism explains many remarkable phenomena.",48000)
        r=layout(s,lambda t:len(t)*25)
        self.assertTrue(all(c["max_width_px"]<=760 for c in r["cues"]))
        with self.assertRaisesRegex(ValueError,"CAPTION_UNFIT"):layout(s,lambda t:len(t)*100)
    def test_short_and_fast_warn_not_hide(self):
        r=layout(speech("Fast.",4800),lambda t:len(t)*25)
        self.assertIn("SHORT_CUE",r["cues"][0]["warnings"])
        self.assertIn("CPS_HIGH",r["cues"][0]["warnings"])
    def test_frame_format(self):
        self.assertEqual(timestamp(1),"00:00:00,033")
        self.assertEqual(timestamp(1,True),"0:00:00.03")
        self.assertEqual(timestamp(30),"00:00:01,000")
    def test_reject_markup(self):
        with self.assertRaises(ValueError):tokens("Hello {bad}.")

    def test_weak_line_break_can_trigger_new_cue(self):
        s=speech("Plot that height against the angle, and a wave appears.",16800)
        # A character-width proxy forces the long combined cue into two lines.
        # The same phrase should instead split at a natural boundary.
        r=layout(s,lambda t:len(t)*28)
        self.assertTrue(all(len(c["lines"])==1 or c["lines"][0].split()[-1].lower().rstrip(",.!?;-") not in {"the","a","and","against","of","to","in"} for c in r["cues"]))
        self.assertEqual(" ".join(l for c in r["cues"] for l in c["lines"]),s.text)
