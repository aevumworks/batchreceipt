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

    def test_output_budget_timeout_and_failures(self):
        import sys,hashlib
        from examples.mux_stream_identity_receipt import bounded_output
        def run(code,limit=65536,seconds=5):
            return bounded_output([sys.executable,"-c",code],limit,seconds)
        r=run("import sys;sys.stdout.buffer.write(b'x'*65536)")
        self.assertEqual(r["sha256"],hashlib.sha256(b"x"*65536).hexdigest());self.assertEqual(r["bytes"],65536)
        self.assertIsNone(r["data"])
        for code in ("import sys;sys.stdout.buffer.write(b'x'*65537)","pass","import sys;print('partial');sys.exit(1)"):
            with self.assertRaises(ValueError):run(code)
        with self.assertRaisesRegex(ValueError,"deadline"):run("import time;time.sleep(5)",seconds=.1)
