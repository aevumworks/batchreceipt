import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_batch_plan_from_csv import compile_plan,HEADER
from batchreceipt import ContractError

ROOT=Path(__file__).resolve().parents[1]

def sha(data):return hashlib.sha256(data).hexdigest()
def data(rows):
    stream=io.StringIO(newline="");w=csv.writer(stream);w.writerow(HEADER);w.writerows(rows)
    return stream.getvalue().encode()

ROWS=[["a","a.xlsx","A2","literal","20",""],
      ["a","a.xlsx","B2","formula","40","=A2*2"],
      ["a","a.xlsx","C2","literal-text","001",""],
      ["b","b.xlsx","A2","literal","21",""],
      ["b","b.xlsx","B2","formula","42","=A2*2"],
      ["b","b.xlsx","C2","literal-text","中文,注释",""]]

class CsvPlanTest(unittest.TestCase):
    def compile(self,raw):
        return compile_plan(raw,sha(raw),"0"*64,"Report",["edit-policy","print-scope"],["A2","B2"])
    def test_exact_typed_values(self):
        raw=data(ROWS);a=self.compile(raw);self.assertEqual(a,self.compile(b"\xef\xbb\xbf"+raw))
        result=json.loads(a)
        self.assertEqual([x["id"] for x in result["jobs"]],["a","b"])
        self.assertEqual(result["jobs"][0]["cells"][2]["value"],"001")
        self.assertEqual(result["jobs"][1]["cells"][2]["value"],"中文,注释")
        self.assertEqual(result["jobs"][1]["cells"][1]["value"],42)
    def test_refusals(self):
        variants=[ROWS+[ROWS[0]],ROWS+[["a","other.xlsx","A3","literal","1",""]],
                  ROWS+[["c","A.xlsx","A2","literal","1",""]],
                  [["a","a.xlsx","A2","literal","001",""]],
                  [["a","a.xlsx","A2","literal","9007199254740992",""]],
                  [["a","a.xlsx","XFE1","literal","2",""]],
                  [["a","a.xlsx","A2","literal-text","x","=1"]],
                  [["a","../a.xlsx","A2","literal","2",""]]]
        for rows in variants:
            with self.subTest(rows=rows),self.assertRaises((ValueError,ContractError)):self.compile(data(rows))
        with self.assertRaises(ValueError):compile_plan(data(ROWS),"f"*64,"0"*64,"Report",["print-scope"],[])
    def test_native_compiled_plan_and_exclusive_output(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook reader and writer")
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);stage=root/"stage";stage.mkdir();template=root/"template.xlsx"
            def make(path,value,text):
                with xlsxwriter.Workbook(path) as book:
                    s=book.add_worksheet("Report")
                    s.write_number(1,0,value,book.add_format({"locked":False}))
                    s.write_formula(1,1,"=A2*2",book.add_format({"locked":True,"hidden":True}),value*2)
                    s.write_string(1,2,text)
                    s.protect("");s.print_area("A1:C2")
            make(template,20,"001");make(stage/"a.xlsx",20,"001");make(stage/"b.xlsx",21,"中文,注释")
            source=root/"plan.csv";source.write_bytes(data(ROWS));plan=root/"plan.json"
            command=[sys.executable,"-S","-B","-O","-m","examples.xlsx_batch_plan_from_csv",str(source),
                     "--require-csv-sha256",sha(source.read_bytes()),"--template-sha256",sha(template.read_bytes()),
                     "--sheet","Report","--check","edit-policy","--check","print-scope",
                     "--policy-cell","A2","--policy-cell","B2","--output",str(plan)]
            r=subprocess.run(command,cwd=ROOT,capture_output=True,timeout=30);self.assertEqual(r.returncode,0,r.stderr)
            pin=json.loads(r.stdout)["plan_sha256"];before=plan.read_bytes();self.assertEqual(sha(before),pin)
            r=subprocess.run(command,cwd=ROOT,capture_output=True,timeout=30);self.assertEqual(r.returncode,2);self.assertEqual(before,plan.read_bytes())
            review=[sys.executable,"-B","-m","examples.xlsx_batch_review","--template",str(template),
                    "--stage",str(stage),"--plan",str(plan),"--require-plan-sha256",pin]
            r=subprocess.run(review,cwd=ROOT,capture_output=True,timeout=30);self.assertEqual(r.returncode,0,r.stderr)
            self.assertTrue(json.loads(r.stdout)["matches"])
            make(stage/"b.xlsx",22,"中文,注释")
            r=subprocess.run(review,cwd=ROOT,capture_output=True,timeout=30);self.assertEqual(r.returncode,1,r.stderr)
            self.assertFalse(json.loads(r.stdout)["matches"])
