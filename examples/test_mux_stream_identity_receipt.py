import unittest
from examples.mux_stream_identity_receipt import review
class TestMuxIdentity(unittest.TestCase):
    def test_same_shape_different_identity(self):
        v={"width":32,"height":32,"frames":2,"sha256":"a"*64}
        a={"rate":8000,"channels":1,"samples":8000,"sha256":"b"*64}
        self.assertTrue(review(v,a,{"video":v,"audio":a})["matched"])
        self.assertFalse(review(v,a,{"video":v|{"sha256":"c"*64},"audio":a})["video_matches"])
        self.assertFalse(review(v,a,{"video":v,"audio":a|{"sha256":"c"*64}})["audio_matches"])
        self.assertFalse(review(v,a,{"video":v,"audio":a|{"samples":7999}})["matched"])
