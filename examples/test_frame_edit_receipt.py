import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent
EXPECTED=json.loads((ROOT/"frame-edit-observed.json").read_text(encoding="utf-8"))
class CaptureTest(unittest.TestCase):
    def test_five_concrete_frame_edit_losses(self):
        self.assertEqual(len(EXPECTED),36)
        self.assertEqual(len({(r["format"],r["frame"],r["order"]) for r in EXPECTED}),36)
        self.assertEqual({(r["format"],r["frame"],r["order"],r["different_pixels"]) for r in EXPECTED if not r["matched"]},
            {("TIFF",0,"late_count",30),("TIFF",1,"late_count",30),("GIF",0,"late_count",30),
             ("GIF",1,"late_count",30),("GIF",0,"late_animated",30)})
        for r in EXPECTED:
            self.assertEqual(r["matched"],r["expected_rgba_sha256"]==r["delivered_rgba_sha256"])

@unittest.skipUnless(importlib.util.find_spec("PIL"),"Pillow optional")
class ReceiptTest(unittest.TestCase):
    def test_actual_cli_and_pinned_original(self):
        from PIL import Image
        from examples.frame_edit_native import source,edit,RECT,COLOR
        from examples.frame_edit_receipt import review,sha
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);p=d/"source.tiff";out=d/"edit.png";source(p,"TIFF")
            pin=sha(p);before=p.read_bytes()
            with Image.open(p) as im:
                im.seek(1);patch=im.convert("RGBA").copy();edit(patch);patch.save(out)
            args=[sys.executable,"-B","-m","examples.frame_edit_receipt",str(p),str(out),
                  "--require-source-sha256",pin,"--frame","1","--rect",*map(str,RECT),"--rgba",*map(str,COLOR)]
            accepted=subprocess.run(args,capture_output=True,text=True,timeout=20)
            self.assertEqual(accepted.returncode,0,accepted.stderr)
            self.assertEqual(json.loads(accepted.stdout)["different_pixels"],0)
            with Image.open(p) as im:
                im.seek(1);im.convert("RGBA").save(out)
            rejected=subprocess.run(args,capture_output=True,text=True,timeout=20)
            self.assertEqual(rejected.returncode,1,rejected.stderr)
            self.assertEqual(json.loads(rejected.stdout)["different_pixels"],30)
            args[args.index(pin)]="0"*64
            self.assertEqual(subprocess.run(args,capture_output=True,timeout=20).returncode,2)
            with self.assertRaises(ValueError):review(p,out,pin,1,(0,0,999,999),COLOR)
            self.assertEqual(p.read_bytes(),before)
    @unittest.skipUnless(shutil.which("magick") or shutil.which("convert"),"ImageMagick optional")
    def test_native_complete_capture(self):
        from examples.frame_edit_native import replay
        self.assertEqual(replay(),EXPECTED)
