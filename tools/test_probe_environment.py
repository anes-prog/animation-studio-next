import unittest
from probe_environment import check_motion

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

if __name__=="__main__": unittest.main()
