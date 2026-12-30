import hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from examples.xlsx_array_mode_receipt import compare
from examples.xlsx_array_mode_replay import run

@unittest.skipUnless(importlib.util.find_spec("xlsxwriter") and importlib.util.find_spec("openpyxl"),"native spreadsheet libraries required")
class NativeArrayMode(unittest.TestCase):
    def test_native_roundtrip(self):
        observed=run()
        self.assertEqual(observed,json.loads(Path(__file__).with_name("xlsx-array-mode-observed.json").read_text()))
        self.assertEqual(sum(r["matches"] for r in observed["cases"]),3)
        self.assertTrue(all(r["same_formulas"] for r in observed["cases"]))
        self.assertEqual(sum(r["changed"] for r in observed["cases"]),6)
    def test_independent_pin_and_same_source(self):
        import xlsxwriter
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"input.xlsx";w=xlsxwriter.Workbook(p);s=w.add_worksheet("Report")
            s.write_dynamic_array_formula("A1:A3","=ROW(A1:A3)");w.close()
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertTrue(compare(p,p,"Report",pin)["matches"])
            with self.assertRaises(ValueError):compare(p,p,"Report","0"*64)
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),pin)

if __name__=="__main__":unittest.main()
