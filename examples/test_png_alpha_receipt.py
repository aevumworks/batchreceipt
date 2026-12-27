import importlib.util
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.png_alpha_receipt import compare

MAGICK=shutil.which("magick") or (shutil.which("convert") if os.name!="nt" else None)


@unittest.skipUnless(importlib.util.find_spec("PIL"),"requires Pillow")
class PNGAlphaReceiptTests(unittest.TestCase):
    def test_native_white_flatten_and_hidden_color_are_distinct_contracts(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp); a=d/"reference.png"; flat=d/"white.png"; hidden=d/"hidden.png"
            source=Image.new("RGBA",(4,1))
            source.putdata([(255,0,0,0),(255,0,0,64),(0,255,0,128),(0,0,255,255)])
            source.save(a)
            Image.alpha_composite(Image.new("RGBA",source.size,"white"),source).convert("RGB").save(flat)
            source.putpixel((0,0),(0,0,255,0));source.save(hidden)
            approved=(a.read_bytes(),flat.read_bytes(),hidden.read_bytes())
            colors=["#ffffff","#000000"]
            original=compare(a,a,colors)
            self.assertTrue(original["rgba_matches"])
            report=compare(a,flat,colors)
            self.assertTrue(report["dimensions_match"]);self.assertFalse(report["received_explicit_alpha"])
            self.assertFalse(report["alpha_matches"]);self.assertFalse(report["rgba_matches"])
            self.assertEqual([r["changed_pixels"] for r in report["backgrounds"]],[0,3])
            report=compare(a,hidden,colors)
            self.assertTrue(report["alpha_matches"]);self.assertFalse(report["rgba_matches"])
            self.assertEqual([r["changed_pixels"] for r in report["backgrounds"]],[0,0])
            for path,policy,bg,code in ((flat,"backgrounds",["#ffffff"],0),
                (flat,"backgrounds",colors,1),(flat,"alpha",colors,1),
                (hidden,"backgrounds",colors,0),(hidden,"rgba",colors,1)):
                args=[sys.executable,"-m","examples.png_alpha_receipt",str(a),str(path),"--require",policy]
                for c in bg:args.extend(["--background",c])
                r=subprocess.run(args,capture_output=True,text=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(json.loads(r.stdout)["matched"],code==0)
            with self.assertRaises(ValueError):compare(a,flat,["#ffffff","#FFFFFF"])
            with self.assertRaises(ValueError):compare(flat,a,colors)
            self.assertEqual(approved,(a.read_bytes(),flat.read_bytes(),hidden.read_bytes()))

    @unittest.skipUnless(MAGICK,"requires ImageMagick")
    def test_independent_native_converter_white_flatten(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);a=d/"reference.png";b=d/"native.png"
            image=Image.new("RGBA",(4,1))
            image.putdata([(255,0,0,0),(255,0,0,64),(0,255,0,128),(0,0,255,255)])
            image.save(a)
            p=subprocess.run([MAGICK,str(a),"-background","white","-alpha","remove","-alpha","off",
                              "-strip","PNG24:"+str(b)],capture_output=True,text=True,timeout=10)
            self.assertEqual(p.returncode,0,p.stderr)
            result=compare(a,b,["#ffffff","#000000"])
            self.assertEqual([r["changed_pixels"] for r in result["backgrounds"]],[0,3])
            self.assertFalse(result["alpha_matches"])
