import importlib.util
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pdf_merge_receipt import compare


class PDFSequenceTests(unittest.TestCase):
    def test_position_and_count_are_distinct(self):
        a,b,c=[((10,10),x) for x in ("a","b","c")]
        self.assertTrue(compare([a,b,c],[a,b,c])["matched"])
        self.assertEqual(compare([a,b,c],[b,a,c])["different_rendered_positions"],[1,2])
        self.assertEqual(compare([a,b,c],[a,a,c])["different_rendered_positions"],[2])
        result=compare([a,b,c],[a,c])
        self.assertEqual(result["different_rendered_positions"],[2])
        self.assertEqual(result["missing_tail_positions"],[3])
        self.assertEqual(compare([a],[a,b])["extra_tail_positions"],[2])
        self.assertFalse(compare([a],[((20,5),"a")])["matched"])


@unittest.skipUnless(shutil.which("pdfunite") and all(importlib.util.find_spec(m) for m in
                     ("pypdfium2","PIL","reportlab")), "optional PDF tools unavailable")
class ActualMergeTests(unittest.TestCase):
    def test_pdfunite_outputs_with_equal_count_but_wrong_order_or_duplicate(self):
        from reportlab.pdfgen.canvas import Canvas
        from pdf_merge_receipt import read_pages
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            refs=[root/f"{i}.pdf" for i in range(1,4)]
            for i,path in enumerate(refs,1):
                canvas=Canvas(str(path),pagesize=(240,180),invariant=True)
                canvas.setFont("Helvetica",18)
                canvas.drawString(24,150,f"Fictional drawing {i}")
                canvas.rect(20+i*12,20,80,60)
                canvas.showPage();canvas.save()
            expected=read_pages(refs)
            for name,selection,changed,missing in (
                ("right",[0,1,2],[],[]),
                ("reordered",[1,0,2],[1,2],[]),
                ("duplicate",[0,0,2],[2],[]),
                ("short",[0,2],[2],[3]),
            ):
                result=root/f"{name}.pdf"
                subprocess.run(["pdfunite",*(str(refs[i]) for i in selection),str(result)],
                               check=True,capture_output=True)
                receipt=compare(expected,read_pages([result]))
                self.assertEqual(receipt["different_rendered_positions"],changed)
                self.assertEqual(receipt["missing_tail_positions"],missing)
                self.assertEqual(receipt["matched"],name=="right")
                if name=="duplicate":
                    proc=subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_merge_receipt.py")),
                                         str(result),*(str(p) for p in refs)],capture_output=True,text=True)
                    self.assertEqual(proc.returncode,1,proc.stderr)
                    self.assertEqual(json.loads(proc.stdout),receipt)
