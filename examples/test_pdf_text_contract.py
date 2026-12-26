from importlib.util import find_spec
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from examples.pdf_text_contract import assess,validate,check


def contract(backend):
    return {"version":1,"backend":backend,"pages":[
        {"page":1,"required":["approved literal"],"forbidden":["stale OCR"]},
        {"page":2,"required":["second page"],"forbidden":[]} ]}


class PDFTextContractTests(unittest.TestCase):
    def test_literal_required_forbidden_and_validation(self):
        spec=validate(contract("pdfium"))
        report=check(spec,{1:"approved literal stale OCR",2:"missing"})
        self.assertEqual(report["pages"][0]["present_forbidden_indices"],[1])
        self.assertEqual(report["pages"][1]["missing_required_indices"],[1])
        self.assertFalse(report["matched"])
        self.assertTrue(check(spec,{1:"approved literal",2:"second page"})["matched"])
        for bad in ({"version":True},{"backend":"unknown"},{"pages":[]},
                    {"pages":[{"page":1,"required":[],"forbidden":["x"]}]},
                    {"pages":[{"page":1,"required":["x"],"forbidden":["x"]}]}):
            with self.assertRaises(ValueError):validate({**spec,**bad})

    @unittest.skipUnless(find_spec("reportlab") and find_spec("pypdfium2"),"PDFium integration unavailable")
    def test_actual_pdfium_page_phrase_contract(self):
        self.native("pdfium")

    @unittest.skipUnless(find_spec("reportlab") and find_spec("pymupdf"),"MuPDF integration unavailable")
    def test_actual_pymupdf_page_phrase_contract(self):
        self.native("pymupdf")

    @unittest.skipUnless(find_spec("reportlab") and find_spec("pypdf"),"pypdf integration unavailable")
    def test_actual_pypdf_page_phrase_contract(self):
        self.native("pypdf")

    @unittest.skipUnless(find_spec("reportlab") and shutil.which("pdftotext") and shutil.which("pdfinfo"),"Poppler integration unavailable")
    def test_actual_poppler_page_phrase_contract(self):
        self.native("poppler")

    def native(self,backend):
        from reportlab.pdfgen.canvas import Canvas
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);plan=root/"plan.json"
            spec=contract(backend);plan.write_text(json.dumps(spec))
            pdf=root/"sample.pdf"
            c=Canvas(str(pdf),pagesize=(240,160))
            c.drawString(10,70,"approved literal");c.showPage()
            c.drawString(10,70,"second page");c.save()
            before=pdf.read_bytes()
            report=assess(pdf,plan)
            self.assertTrue(report["matched"],backend)
            spec["reader_version"]=report["reader_version"]
            plan.write_text(json.dumps(spec))
            self.assertTrue(assess(pdf,plan)["matched"])
            spec["pages"][0]["forbidden"]=["approved literal"]
            spec["pages"][0]["required"]=["missing phrase"]
            plan.write_text(json.dumps(spec))
            proc=subprocess.run([sys.executable,"-m","examples.pdf_text_contract",str(pdf),str(plan)],
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertNotIn("approved literal",proc.stdout)
            self.assertEqual(json.loads(proc.stdout)["pages"][0]["present_forbidden_indices"],[1])
            spec["reader_version"]="not the observed reader"
            plan.write_text(json.dumps(spec))
            self.assertEqual(subprocess.run([sys.executable,"-m","examples.pdf_text_contract",str(pdf),str(plan)],
                                            capture_output=True).returncode,2)
            self.assertEqual(pdf.read_bytes(),before)
