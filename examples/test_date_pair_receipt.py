import csv
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT=pathlib.Path(__file__).with_name("date_receipt.py")
class PairTest(unittest.TestCase):
    def compare(self, a, b, *opts):
        with tempfile.TemporaryDirectory() as d:
            left, right = pathlib.Path(d)/"a.csv", pathlib.Path(d)/"b.csv"
            for path, header, rows in [(left,["row","date"],a),(right,["key","stamp"],b)]:
                with path.open("w",encoding="utf-8-sig",newline="") as f:
                    csv.writer(f).writerows([header,*rows])
            r=subprocess.run([sys.executable,str(SCRIPT),str(left),"--key","row","--date","date",
                              "--month","2026-02","--after",str(right),"--after-key","key","--after-date","stamp",*opts],capture_output=True,text=True)
            return r.returncode,json.loads(r.stdout) if r.stdout else None
    def test_independent(self):
        x=[("a","02/03/2026"),("b","03/02/2026")]
        c,r=self.compare(x,x)
        self.assertEqual((c,r["min"],r["max"],r["possible"]),(1,0,2,["a","b"]))
    def test_same_convention(self):
        x=[("a","02/03/2026"),("b","03/02/2026")]
        c,r=self.compare(x,x,"--same-convention")
        self.assertEqual((c,r["min"],r["max"]),(0,0,0))
    def test_anchors_conflict(self):
        c,r=self.compare([("a","13/02/2026")],[("a","02/13/2026")],"--same-convention")
        self.assertEqual((c,r["status"]),(2,"no_shared_convention"))
    def test_blank(self):
        c,r=self.compare([("a","")],[("b","2026-03-01")])
        self.assertEqual((c,r["min"],r["max"],r["possible"]),(1,0,1,["a"]))
    def test_empty(self):
        c,r=self.compare([("a","2026-02-01")],[])
        self.assertEqual((c,r["min"],r["max"]),(1,1,1))
        self.assertEqual(self.compare([],[]),(2,None))
    def test_explicit_opposite(self):
        x=[("a","02/03/2026"),("b","03/02/2026")]
        c,r=self.compare(x,x,"--convention","DMY","--after-convention","MDY")
        self.assertEqual((c,r["min"],r["max"],r["certain"]),(1,2,2,["a","b"]))
    def test_bad_date(self):
        c,r=self.compare([("a","2026-02-29")],[("a","2026-02-02")])
        self.assertEqual((c,r["status"]),(2,"invalid"))
    def test_reordered_columns_and_records(self):
        c,r=self.compare([("甲","2026-02-01"),("b","2026-03-01")],[("b","2026-03-01"),("甲","2026-02-01")])
        self.assertEqual((c,r["min"],r["max"]),(0,0,0))

if __name__=="__main__":
    unittest.main()
