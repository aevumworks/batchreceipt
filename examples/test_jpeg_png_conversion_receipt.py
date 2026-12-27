import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from examples.jpeg_orientation_receipt import compare, inspect
from examples.test_jpeg_orientation_receipt import fixture

REPO=Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("PIL"), "optional Pillow")
class JPEGPNGConversionTests(unittest.TestCase):
    def test_native_png_delivery_and_policy(self):
        from PIL import Image, ImageOps
        _, original, first=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for o in range(1,9):
                ex=Image.Exif();ex[274]=o
                source=root/f"{o}.jpg";source.write_bytes(original.replace(first,ex.tobytes()))
                raw=root/f"{o}-raw.png";oriented=root/f"{o}-oriented.png"
                with Image.open(source) as im:
                    # New RGB image copies pixels only, not inherited EXIF.
                    Image.frombytes("RGB",im.size,im.tobytes()).save(raw)
                    with ImageOps.exif_transpose(im) as shown:
                        Image.frombytes("RGB",shown.size,shown.tobytes()).save(oriented)
                a=compare(source,raw,policy="oriented",delivered_format="PNG")
                b=compare(source,oriented,policy="oriented",delivered_format="PNG")
                self.assertTrue(a["raw_matches"])
                self.assertEqual(a["matches"],o==1)
                self.assertTrue(b["matches"])
                self.assertFalse(b["delivered"]["orientation_present"])
            proc=subprocess.run([sys.executable,"-m","examples.jpeg_orientation_receipt",
                str(root/"6.jpg"),str(root/"6-oriented.png"),"--policy","oriented",
                "--delivered-format","png"],capture_output=True,cwd=REPO)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertTrue(json.loads(proc.stdout)["oriented_matches"])
            with self.assertRaises(ValueError):
                compare(root/"6.jpg",root/"6-oriented.png",policy="oriented")
            bad=root/"alpha.png";Image.new("RGBA",(3,3)).save(bad)
            with self.assertRaises(ValueError):inspect(bad,expected_format="PNG")
            bad=root/"transparent.png";Image.new("RGB",(3,3)).save(bad,transparency=(0,0,0))
            with self.assertRaises(ValueError):inspect(bad,expected_format="PNG")
            bad=root/"animated.png"
            frames=[Image.new("RGB",(3,3),c) for c in ("red","blue")]
            frames[0].save(bad,save_all=True,append_images=frames[1:],duration=100,loop=0)
            with self.assertRaises(ValueError):inspect(bad,expected_format="PNG")

    @unittest.skipUnless(shutil.which("magick"), "optional ImageMagick 7 CLI")
    def test_native_imagemagick_batch_presence_and_orientation(self):
        from PIL import Image
        _, original, first=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); sources=root/"sources";sources.mkdir()
            inputs=[]
            for o in range(1,9):
                ex=Image.Exif();ex[274]=o
                key=f"frame-{o}"
                source=sources/f"{key}.jpg";source.write_bytes(original.replace(first,ex.tobytes()))
                inputs.append({"id":key,"artifacts":[{"path":key+".png","kind":"nonempty"}]})
            contract=root/"contract.json"
            contract.write_text(json.dumps({"version":1,"inputs":inputs}),encoding="utf-8")
            for name,flags,expected in (
                ("strip",["-strip"],[f"frame-{i}" for i in range(2,9)]),
                ("orient-strip",["-auto-orient","-strip"],[]),
            ):
                stage=root/name;stage.mkdir()
                before={p:p.read_bytes() for p in sources.iterdir()}
                for item in inputs:
                    k=item["id"]
                    subprocess.run(["magick",str(sources/(k+".jpg")),*flags,
                                    "PNG24:"+str(stage/(k+".png"))],check=True,timeout=15)
                # Normal BatchReceipt contract checks only declared files.
                proc=subprocess.run([sys.executable,str(REPO/"batchreceipt.py"),"--verify-stage",
                    "--contract",str(contract),"--stage",str(stage)],capture_output=True,timeout=20)
                self.assertEqual(proc.returncode,0,proc.stderr)
                self.assertTrue(json.loads(proc.stdout)["artifacts_match"])
                wrong=[]
                for item in inputs:
                    k=item["id"]
                    receipt=compare(sources/(k+".jpg"),stage/(k+".png"),policy="oriented",
                                    delivered_format="PNG")
                    if not receipt["matches"]:wrong.append(k)
                self.assertEqual(wrong,expected)
                self.assertEqual(before,{p:p.read_bytes() for p in sources.iterdir()})
