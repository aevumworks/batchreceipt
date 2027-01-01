import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.pdf_dingbat_width_receipt import review

class WidthReviewTests(unittest.TestCase):
    def test_exact_roster(self):
        self.assertTrue(review({"33":974},{"33":974.0})["matched"])
        self.assertFalse(review({"33":974},{"33":1580})["matched"])
        for approved,actual in [({"33":974},{}),({"033":974},{"033":974}),({"33":True},{"33":974}),({"33":974},{"33":float("nan")})]:
            with self.assertRaises(ValueError):review(approved,actual)
    @unittest.skipUnless(importlib.util.find_spec("pypdf") and importlib.util.find_spec("reportlab"),"optional native dependencies")
    def test_actual_pdf_direct_receipt(self):
        from examples.pdf_dingbat_width_native import pdf
        with tempfile.TemporaryDirectory() as d:
            p=Path(d,"plan.json");f=Path(d,"actual.pdf");p.write_text(json.dumps({"page":1,"font":"/F2","widths":{"70":793}}))
            for declare,code in [(False,1),(True,0)]:
                f.write_bytes(pdf(70,793,10,0.5,declare));plan_pin=hashlib.sha256(p.read_bytes()).hexdigest();pdf_pin=hashlib.sha256(f.read_bytes()).hexdigest()
                cmd=[sys.executable,"-B","-m","examples.pdf_dingbat_width_receipt",str(p),str(f),"--require-plan-sha256",plan_pin,"--require-pdf-sha256",pdf_pin]
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,code)
                self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
    @unittest.skipUnless(importlib.util.find_spec("pypdf"),"optional pypdf")
    def test_pinned_demo_pdfs(self):
        from examples.pdf_dingbat_width_receipt import native_widths
        root=Path(__file__).with_name("pdf-dingbat-demo")
        expected={"70":793}
        for name,match in [("bare.pdf",False),("declared.pdf",True)]:
            data=(root/name).read_bytes()
            self.assertEqual(review(expected,native_widths(data,1,"/F2",expected))["matched"],match)
if __name__=="__main__":unittest.main()
