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

    def test_plan_requires_typed_metadata_and_pin(self):
        import json,hashlib
        from examples.mux_stream_identity_receipt import approved_plan
        v={"width":32,"height":32,"frames":2,"sha256":"a"*64}
        a={"rate":8000,"channels":1,"samples":8000,"sha256":"b"*64}
        def check(p):
            b=json.dumps(p).encode()
            return approved_plan(b,hashlib.sha256(b).hexdigest())
        self.assertEqual(check({"video":v,"audio":a}),{"video":v,"audio":a})
        for plan in ({"video":v|{"frames":True},"audio":a},{"video":v,"audio":a|{"sha256":"z"*64}},{"video":v},{"video":v,"audio":a,"extra":0}):
            with self.assertRaises(ValueError):check(plan)
        b=b'{"video":{},"video":{},"audio":{}}'
        with self.assertRaises(ValueError):approved_plan(b,hashlib.sha256(b).hexdigest())
