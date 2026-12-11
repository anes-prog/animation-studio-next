import unittest
from probe_environment import check_motion, validate_normalization_input

def image_at(x):
    w,h=135,240
    frame=bytearray(w*h*3)
    for y in range(20,30):
        for px in range(x,x+10):
            i=(y*w+px)*3
            frame[i:i+3]=bytes((0,220,255))
    return bytes(frame)

class MotionTests(unittest.TestCase):
    def test_expected_translation(self):
        self.assertGreater(check_motion(image_at(15)+image_at(100))[1],90)
    def test_static_rejected(self):
        with self.assertRaises(ValueError): check_motion(image_at(15)*2)
    def test_missing_target_rejected(self):
        with self.assertRaises(ValueError): check_motion(bytes(135*240*3*2))
    def test_wrong_length(self):
        with self.assertRaises(ValueError): check_motion(b"")

class AspectTests(unittest.TestCase):
    def fixture(self):
        return {"codec_type":"video","width":540,"height":960,
                "codec_name":"h264","pix_fmt":"yuv420p","r_frame_rate":"30/1",
                "avg_frame_rate":"30/1","nb_read_frames":"60","duration":"2.0"}
    def test_missing_sar_is_normalizable(self):
        self.assertNotIn("sample_aspect_ratio",validate_normalization_input([self.fixture()]))
    def test_square_sar_is_normalizable(self):
        self.assertEqual(validate_normalization_input([dict(self.fixture(),sample_aspect_ratio="1:1")])["sample_aspect_ratio"],"1:1")
    def test_non_square_sar_rejected(self):
        with self.assertRaises(ValueError):
            validate_normalization_input([dict(self.fixture(),sample_aspect_ratio="4:3")])
    def test_wrong_size_rejected(self):
        with self.assertRaises(ValueError):
            validate_normalization_input([dict(self.fixture(),width=960)])
    def test_wrong_frame_count_rejected(self):
        with self.assertRaises(ValueError):
            validate_normalization_input([dict(self.fixture(),nb_read_frames="59")])

if __name__=="__main__": unittest.main()
