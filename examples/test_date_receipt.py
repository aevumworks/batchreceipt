import csv
import json
from pathlib import Path
import subprocess
import tempfile
import sys
import unittest

SCRIPT = Path(__file__).with_name("date_receipt.py")
class DateReceiptTest(unittest.TestCase):
    def invoke(self, rows, *extra):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"records.csv"
            with p.open("w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows([["row","date"],*rows])
            r = subprocess.run([sys.executable,str(SCRIPT),str(p),"--key","row","--date","date","--month","2026-02",*extra],capture_output=True,text=True)
            return r.returncode, json.loads(r.stdout) if r.stdout else None
    def test_equal_counts_different_rows(self):
        code, report = self.invoke([("a","02/03/2026"),("b","03/02/2026")])
        self.assertEqual((code,report["min"],report["max"],report["ambiguous"]),(1,1,1,["a","b"]))
    def test_valid_dmy_anchor(self):
        code, report=self.invoke([("甲","13/02/2026"),("b","02/03/2026")])
        self.assertEqual((code,report["certain"]),(0,["甲"]))
    def test_explicit_mdy(self):
        code, report=self.invoke([("a","02/03/2026"),("b","03/02/2026")],"--convention","MDY")
        self.assertEqual((code,report["certain"]),(0,["a"]))
    def test_conflicting_anchors(self):
        code, report=self.invoke([("a","13/02/2026"),("b","02/13/2026")])
        self.assertEqual((code,report["status"]),(2,"no_consistent_convention"))
    def test_blank_bounds(self):
        code, report=self.invoke([("a","2026-02-01"),("b","")])
        self.assertEqual((code,report["min"],report["max"]),(1,1,2))
    def test_bad_date(self):
        code, report=self.invoke([("a","2026-02-29")])
        self.assertEqual(code,2)
    def test_trailing_newline(self):
        code, report=self.invoke([("a","01/02/2026\n")])
        self.assertEqual(code,2)
    def test_duplicate_key(self):
        code, report=self.invoke([("a","2026-02-01"),("a","2026-02-02")])
        self.assertEqual((code,report),(2,None))
    def test_empty(self):
        self.assertEqual(self.invoke([]),(2,None))
    def test_ambiguous_date_same_membership(self):
        code, report=self.invoke([("a","03/04/2026"),("b","2026-02-07")])
        self.assertEqual((code,report["certain"]),(0,["b"]))

if __name__=="__main__":
    unittest.main()

