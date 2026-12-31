import importlib.util
import unittest
from examples.pptx_freeform_receipt import review
from examples.pptx_freeform_replay import run

@unittest.skipUnless(importlib.util.find_spec("pptx"),"requires python-pptx")
class FreeformTests(unittest.TestCase):
    def test_native_exact_projection(self):
        r=run()["rows"]; self.assertEqual(len(r),24)
        self.assertEqual(sum(x["matched"] for x in r),16)
    def test_refuse_bad_plan(self):
        for plan in ({}, {"slide_part":"ppt/slides/slide1.xml","shape_id":2,"vertices":[[1,2],[3,4.5]],"closed":True}):
            with self.assertRaises(ValueError):review(b"",plan)
    def test_cli_pin_and_wrong_vertices(self):
        import hashlib,json,subprocess,sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from pptx import Presentation
        p=Presentation();s=p.slides.add_slide(p.slide_layouts[6])
        b=s.shapes.build_freeform(10,20);b.add_line_segments([(30,20),(20,40)]);shape=b.convert_to_shape()
        with TemporaryDirectory() as d:
            f=Path(d)/"actual.pptx";plan=Path(d)/"approved.json";p.save(f);original=f.read_bytes()
            for points,code in (([[10,20],[30,20],[20,40]],0),([[10,20],[31,20],[20,40]],1)):
                raw=json.dumps({"slide_part":"ppt/slides/slide1.xml","shape_id":shape.shape_id,"vertices":points,"closed":True}).encode()
                plan.write_bytes(raw)
                cmd=[sys.executable,"-B","-m","examples.pptx_freeform_receipt",str(f),str(plan),"--plan-sha256"]
                self.assertEqual(subprocess.run(cmd+[hashlib.sha256(raw).hexdigest()],capture_output=True).returncode,code)
                self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
                self.assertEqual(f.read_bytes(),original)
                self.assertEqual(plan.read_bytes(),raw)
