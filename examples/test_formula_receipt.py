import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    import openpyxl
    import xlsxwriter
except ImportError:
    openpyxl = xlsxwriter = None
if openpyxl:
    from formula_receipt import audit


@unittest.skipUnless(openpyxl and xlsxwriter, "requires optional openpyxl and XlsxWriter")
class FormulaReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "book.xlsx"

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, values, formula="=SUM(A1:A2)", cache=None, address="C1"):
        with xlsxwriter.Workbook(self.path) as w:
            s = w.add_worksheet("Totals")
            for i, v in enumerate(values):
                s.write(i, 0, v)
            if cache is None:
                s.write_formula(address, formula)
            else:
                s.write_formula(address, formula, None, cache)

    def check(self, *, address="C1"):
        before = hashlib.sha256(self.path.read_bytes()).digest()
        result = audit(self.path, "Totals", [address])[0]
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)
        return result

    def test_actual_default_zero(self):
        self.make([10,20])
        r=self.check()
        self.assertEqual((r["status"],r["expected"],r["cached"]),("mismatch",30,0))

    def test_correct_zero_is_not_stale(self):
        self.make([10,-10])
        r=self.check()
        self.assertEqual((r["status"],r["expected"],r["cached"]),("matches",0,0))

    def test_correct_explicit_cache(self):
        self.make([10,20],cache=30,formula="=SUM($A$1:$A$2)")
        self.assertEqual(self.check()["status"],"matches")

    def test_wrong_nonzero_cache(self):
        self.make([10,20],cache=29)
        self.assertEqual(self.check()["status"],"mismatch")

    def test_cache_removed_by_editing(self):
        self.make([10,20],cache=30)
        book=openpyxl.load_workbook(self.path)
        book.active["A2"]=40
        book.save(self.path)
        book.close()
        r=self.check()
        self.assertEqual((r["status"],r["expected"],r["cached"]),("missing_or_empty_cache",50,None))

    def test_nonnumeric_caches(self):
        for value in (True,"30","#N/A"):
            with self.subTest(value=value):
                self.make([10,20],cache=value)
                self.assertEqual(self.check()["status"],"nonnumeric_cache")

    def test_abstain_on_unsupported_references(self):
        for values in ([10,True],[10,"20"],[10,0.5],[10,None],[10,"=20"],[999999999999999,-999999999999999]):
            with self.subTest(values=values):
                self.make(values)
                self.assertEqual(self.check()["status"],"unsupported")

    def test_unsupported_formula_shapes(self):
        for f in ("=AVERAGE(A1:A2)","=SUM(A1,A2)","=SUM(A2:A1)","=SUM(A1:C1)","=SUM(A1:A10001)","=SUM(Totals!A1:A2)","=SUM(XFE1:XFE2)"):
            with self.subTest(f=f):
                self.make([10,20],formula=f)
                self.assertEqual(self.check()["status"],"unsupported")

    def test_bad_targets(self):
        self.make([10,20])
        for addresses in ([],["C1","$C$1"],["A1:A2"],["XFE1"],["A1048577"]):
            with self.subTest(addresses=addresses),self.assertRaises(ValueError):
                audit(self.path,"Totals",addresses)
        with self.assertRaises(ValueError):
            audit(self.path,"missing",["C1"])

    def test_cli_exit_and_json(self):
        self.make([10,20])
        cmd=[sys.executable,str(Path(__file__).with_name("formula_receipt.py")),str(self.path),"--sheet","Totals","--cell","C1"]
        r=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)["cells"][0]["expected"],30)
        self.path.write_bytes(b"invalid")
        r=subprocess.run(cmd,capture_output=True,text=True)
        self.assertEqual(r.returncode,2)
        self.assertEqual(r.stdout,"")


if __name__=="__main__":
    unittest.main()
