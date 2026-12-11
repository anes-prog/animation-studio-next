"""Numeric oracle tests independent of Manim. Not an actual render."""
import math
import unittest
from verify_motion_study import W,H,N,morph_oracle,wave_oracle,native_curve_center

def sample(morph=False,n=0):
    frame=bytearray(W*H*3)
    for y in range(85,155):
        for x in range(10,125):
            dx=x-67; dy=y-119.5
            if morph:
                # Superellipse interpolates between a square and a circle.
                p=2+28*(1-n/(N-1))
                cyan=(abs(dx)/22.5)**p+(abs(dy)/22.5)**p<=1
                gold=False
            else:
                theta=2*math.pi*n/N
                yy=119.5-21*math.sin(math.pi*(dx/15)/3.3-theta)
                cyan=abs(y-yy)<1.5
                gold=dx*dx+(y-(119.5+21*math.sin(theta)))**2<6
            if cyan or gold:
                i=(y*W+x)*3
                frame[i:i+3]=bytes((255,202,85) if gold else (0,229,255))
    return bytes(frame)

def stripe(n):
    result=bytearray(8*320*3)
    theta=2*math.pi*n/N
    for x in range(8):
        world=(x+364+0.5-270)/60
        yy=479.5-84*math.sin(math.pi*world/3.3-theta)
        for y in range(320):
            if abs(y+320-yy)<2:
                i=(y*8+x)*3
                result[i:i+3]=bytes((0,229,255))
    return bytes(result)

class OracleTests(unittest.TestCase):
    def test_morph(self):
        self.assertGreater(morph_oracle([sample(True,n) for n in range(N)])["distinct_area_values"],15)
    def test_frozen_morph(self):
        with self.assertRaises(ValueError): morph_oracle([sample(True,0)]*N)
    def test_wave(self):
        self.assertLess(wave_oracle([sample(False,n) for n in range(N)],[stripe(n) for n in range(N)])["max_marker_error_135px"],3.5)
    def test_frozen_wave(self):
        with self.assertRaises(ValueError): wave_oracle([sample(False,0)]*N,[stripe(0)]*N)

    def test_native_curve_missing_rejected(self):
        with self.assertRaises(ValueError): native_curve_center(bytes(8*320*3))
    def test_native_curve_frozen_rejected(self):
        with self.assertRaises(ValueError):
            wave_oracle([sample(False,n) for n in range(N)],[stripe(0)]*N)

if __name__=="__main__": unittest.main()
