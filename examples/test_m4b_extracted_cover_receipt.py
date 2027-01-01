import unittest
from fractions import Fraction
from examples.m4b_extracted_cover_receipt import compare

class ExtractedCover(unittest.TestCase):
    def test_exact_and_tolerated(self):
        a=(1,1,b"\xff\x00\x00\xff");b=(1,1,b"\xfd\x02\x00\xff")
        self.assertFalse(compare(a,b,Fraction(0),0)["matches"])
        self.assertTrue(compare(a,b,Fraction(1),2)["matches"])
        self.assertFalse(compare(a,b,Fraction(1),1)["matches"])
    def test_reshaped(self):
        a=(1,2,b"\x00"*8);b=(2,1,b"\x00"*8)
        self.assertFalse(compare(a,b,Fraction(255),255)["matches"])
    def test_invalid(self):
        for a,m,x in [((1,1,b""),Fraction(0),0),((1,1,b"\x00"*4),Fraction(-1),0),((1,1,b"\x00"*4),Fraction(0),256)]:
            with self.assertRaises(ValueError):compare(a,(1,1,b"\x00"*4),m,x)
