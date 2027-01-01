import unittest
from examples.png_user_comment_receipt import decode_comment

class CommentTest(unittest.TestCase):
    def test_prefix(self):
        self.assertEqual(decode_comment(b"ASCII\0\0\0Screenshot"),"Screenshot")
        for value in (b"UNICODE\0\0x",b"ASCII\0\0\0a\0b"):
            with self.assertRaises(ValueError):decode_comment(value)

    def test_unicode(self):
        for encoding,bom in (("utf-16-le",b"\xff\xfe"),("utf-16-be",b"\xfe\xff")):
            raw=b"UNICODE\0"+bom+"截图 🌙".encode(encoding)
            self.assertEqual(decode_comment(raw),"截图 🌙")
        for raw in (b"UNICODE\0"+"截图".encode("utf-16-le"),b"UNICODE\0\xff\xfe\x00"):
            with self.assertRaises(ValueError):decode_comment(raw)

    def test_actual_png_files(self):
        from examples.try_png_user_comment_demo import trial
        self.assertTrue(trial()["demo_ok"])
    def test_cli(self):
        import hashlib,json,subprocess,sys,tempfile
        from pathlib import Path
        from examples.try_png_user_comment_demo import TEXT
        png=Path(__file__).with_name("png-comment-demo")/"le.png"
        with tempfile.TemporaryDirectory() as td:
            plan=Path(td)/"plan.json"
            value={"image_description":None,"exif_user_comment":TEXT,
                   "xmp_description":None,"xmp_user_comment":TEXT}
            plan.write_text(json.dumps(value));before=png.read_bytes(),plan.read_bytes()
            args=[sys.executable,"-S","-B","-m","examples.png_user_comment_receipt",str(png),str(plan),"--require-plan-sha256"]
            for pin,code in [(hashlib.sha256(before[1]).hexdigest(),0),("0"*64,2)]:
                r=subprocess.run(args+[pin],capture_output=True,timeout=10)
                self.assertEqual(r.returncode,code,r.stderr)
            self.assertEqual(before,(png.read_bytes(),plan.read_bytes()))
