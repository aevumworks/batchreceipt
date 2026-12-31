import json
import unittest
from pathlib import Path
from examples.pdf_space_width_receipt import review
ROOT=Path(__file__).resolve().parent
class SpaceWidthTest(unittest.TestCase):
    def test_literal(self):
        p={"page":0,"space_width":250,"text":"A B C"}
        self.assertTrue(review(p,"A B C")["match"])
        self.assertEqual(review(p,"A BC")["first_difference"],3)
        with self.assertRaises(ValueError):review({**p,"space_width":False},"A B C")
    def test_observed(self):
        for ver,fail in (("6214",0),("742",8)):
            data=json.loads((ROOT/f"pdf-space-width-{ver}-observed.json").read_bytes())
            self.assertEqual(len(data["cases"]),48)
            self.assertEqual(sum(not review({"page":0,"space_width":x["width"],"text":x["expected"]},x["observed"])["match"] for x in data["cases"]),fail)
    def test_native_cli(self):
        import hashlib,subprocess,sys,tempfile
        try:import pypdf
        except ImportError:self.skipTest("optional pypdf")
        from examples.pdf_space_width_replay import build
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);pdf=d/"source.pdf";plan=d/"plan.json"
            raw=build("A B C","DEF",0);pdf.write_bytes(raw)
            row={"page":0,"space_width":250,"text":"A B CDEF"}
            plan.write_text(json.dumps(row),encoding="utf8")
            cmd=[sys.executable,"-B","-m","examples.pdf_space_width_receipt",str(plan),str(pdf),
                 "--require-plan-sha256",hashlib.sha256(plan.read_bytes()).hexdigest(),
                 "--require-pdf-sha256",hashlib.sha256(raw).hexdigest()]
            result=subprocess.run(cmd,cwd=ROOT.parent,capture_output=True)
            if pypdf.__version__ in ("6.21.4","7.4.2"):
                self.assertEqual(result.returncode,0 if pypdf.__version__=="6.21.4" else 1,result.stderr)
            else:self.assertIn(result.returncode,(0,1),result.stderr)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],cwd=ROOT.parent,capture_output=True).returncode,2)
