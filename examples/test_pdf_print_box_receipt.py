import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pdf_print_box_receipt import geometry, review


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in
                        ("pypdf", "pypdfium2", "PIL", "reportlab"))
                     and shutil.which("pdfunite"), "optional PDF tools unavailable")
class PrintBoxTests(unittest.TestCase):
    def test_native_merge_preserves_render_but_loses_print_boxes(self):
        from pypdf import PdfWriter
        from pypdf.generic import RectangleObject, FloatObject, NameObject
        from reportlab.pdfgen.canvas import Canvas
        from pdf_merge_receipt import compare, read_pages
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = []
            for i in range(2):
                raw = root / f"raw{i}.pdf"
                c = Canvas(str(raw), pagesize=(300,400), invariant=True)
                c.drawString(40, 350, f"Fictional print label {i}")
                c.rect(40, 100, 200, 200)
                c.showPage()
                c.save()
                w = PdfWriter(clone_from=raw)
                p = w.pages[0]
                p.trimbox = RectangleObject([20+i,30,280,370])
                p.bleedbox = RectangleObject([10,15,290,385])
                p.artbox = RectangleObject([25,35,275,365])
                src = root / f"source{i}.pdf"
                w.write(src)
                refs.append(src)
            bad = root / "poppler.pdf"
            subprocess.run(["pdfunite", *map(str, refs), str(bad)], check=True, capture_output=True)
            good = root / "pypdf.pdf"
            w = PdfWriter()
            for path in refs:
                w.append(path)
            w.write(good)
            expected = read_pages(refs, include_text=True)
            for path in (bad, good):
                self.assertTrue(compare(expected, read_pages([path], include_text=True))["matched"])
            self.assertTrue(review(good, refs)["matched"])
            receipt = review(bad, refs)
            self.assertEqual(receipt["differences"], [
                {"page": i, "fields": ["trimbox", "bleedbox", "artbox"]} for i in (1,2)])
            self.assertFalse(receipt["matched"])
            unit_change = root / "unit.pdf"
            w = PdfWriter(clone_from=good)
            w.pages[1][NameObject("/UserUnit")] = FloatObject(2)
            w.write(unit_change)
            self.assertEqual(review(unit_change, refs)["differences"], [
                {"page": 2, "fields": ["user_unit"]}])
            for path, code in ((good,0),(bad,1),(unit_change,1)):
                p = subprocess.run([sys.executable, "-O", str(Path(__file__).with_name(
                    "pdf_print_box_receipt.py")), str(path), *map(str, refs)],
                    capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stderr)
                self.assertEqual(json.loads(p.stdout), review(path, refs))
            self.assertFalse(review(refs[0], refs)["matched"])
            # Effective box defaults are permitted; explicitly malformed geometry is not.
            w = PdfWriter(clone_from=refs[0])
            w.pages[0].trimbox = RectangleObject([280,30,20,370])
            malformed = root / "malformed.pdf"
            w.write(malformed)
            with self.assertRaises(ValueError):
                geometry(malformed.read_bytes())
