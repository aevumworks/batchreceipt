import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.pptx_pdf_delivery_receipt import expected, match_pages, plan_from_bytes


class SlidePDFTests(unittest.TestCase):
    def test_anchor_order_and_ambiguity(self):
        anchors = {"256": "One", "257": "Two", "258": "Three"}
        for pages, result in [(["One\n", "Three\n"], True), (["Three", "One"], False),
                              (["One\nOne", "Three"], False), (["One\nTwo", "Three"], False),
                              (["One"], False), (["One", "Three", "Two"], False)]:
            self.assertEqual(match_pages(["256", "258"], anchors, pages)["matched"], result)
        spec = {"source_sha256": "0"*64, "policy": "visible",
                "anchors": [{"slide_id": sid, "anchor": v} for sid,v in anchors.items()]}
        raw = json.dumps(spec).encode()
        pin = hashlib.sha256(raw).hexdigest()
        self.assertEqual(plan_from_bytes(raw,pin)[2], anchors)
        with self.assertRaises(ValueError):plan_from_bytes(raw,"0"*64)
        spec["anchors"][1]["anchor"] = "One"
        raw = json.dumps(spec).encode()
        with self.assertRaises(ValueError):plan_from_bytes(raw,hashlib.sha256(raw).hexdigest())

    @unittest.skipUnless(find_spec("pptx") and find_spec("pymupdf"), "optional native readers")
    def test_native_slide_to_pdf_policy_receipt(self):
        from pptx import Presentation
        import pymupdf
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);source=root/"deck.pptx";plan=root/"plan.json"
            p=Presentation();rows=[]
            for name in ("One","Two","Three"):
                slide=p.slides.add_slide(p.slide_layouts[5]);slide.shapes.title.text=name
                rows.append({"slide_id":str(slide.slide_id),"anchor":name})
            p.slides[1]._element.set("show","0");p.save(source)
            raw=source.read_bytes()
            for policy, wanted in (("all", ["One","Two","Three"]), ("visible",["One","Three"])):
                spec={"source_sha256":hashlib.sha256(raw).hexdigest(),"policy":policy,"anchors":rows}
                plan.write_bytes(json.dumps(spec).encode())
                pin=hashlib.sha256(plan.read_bytes()).hexdigest()
                for names in (wanted, list(reversed(wanted)), ["One","Two","Three"] if policy=="visible" else ["One","Three"]):
                    pdf=root/"candidate.pdf"
                    with pymupdf.open() as d:
                        for name in names:d.new_page().insert_text((36,36),name)
                        d.save(pdf)
                    before=pdf.read_bytes()
                    cmd=[sys.executable,"-B","-m","examples.pptx_pdf_delivery_receipt",str(source),str(pdf),str(plan),"--require-plan-sha256",pin]
                    r=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
                    self.assertEqual(r.returncode,int(names!=wanted),r.stderr)
                    self.assertNotIn("One",r.stdout)
                    self.assertEqual(pdf.read_bytes(),before)
            self.assertEqual(source.read_bytes(),raw)
