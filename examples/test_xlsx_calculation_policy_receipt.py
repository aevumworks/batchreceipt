import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.xlsx_calculation_policy_receipt import compare, read
from examples.xlsx_declaration_receipt import compare as combined
from examples.xlsx_batch_review import observe


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


class CalculationPolicyTests(unittest.TestCase):
    def test_declaration_normalization_and_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            def workbook(name,element):
                p=root/(name+".xlsx")
                with ZipFile(p,"w") as z:
                    z.writestr("xl/workbook.xml",
                        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'+element+'</workbook>')
                return p
            approved=workbook("approved",'<calcPr calcId="123" calcMode="auto" iterate="1" iterateDelta="0.0010"/>')
            equivalent=workbook("equivalent",'<calcPr calcId="999" calcCompleted="0" calcMode="auto" iterate="true" iterateDelta="1e-3"/>')
            self.assertTrue(compare(approved,equivalent)["matches"])
            for name,calc,keys in (
                ("mode",'<calcPr calcMode="manual" iterate="1" iterateDelta="0.001"/>',["calcMode"]),
                ("absent","",["calcMode","iterate","iterateDelta"]),
                ("changed",'<calcPr calcMode="auto" iterate="1" iterateDelta="0.001001"/>',["iterateDelta"]),
            ):
                self.assertEqual(compare(approved,workbook(name,calc))["different"],keys)
            for name,calc in (
                ("duplicate",'<calcPr/><calcPr/>'),
                ("invalid",'<calcPr calcMode="other"/>'),
                ("unknown",'<calcPr foo="1"/>'),
                ("badbool",'<calcPr iterate="2"/>'),
                ("badnum",'<calcPr iterateDelta="1_0"/>'),
                ("badcount",'<calcPr iterateCount="-1"/>'),
            ):
                with self.subTest(name=name),self.assertRaises(ValueError):read(workbook(name,calc))
            with self.assertRaises(ValueError):compare(workbook("empty",'<calcPr calcId="1"/>'),equivalent)
            with self.assertRaises(ValueError):combined(approved,equivalent,None,["calculation-policy"])
            with self.assertRaises(ValueError):combined(approved,equivalent,None,["calculation-policy"],approved_sha256="0"*64)
            matched,code=combined(approved,equivalent,None,["calculation-policy"],approved_sha256=sha(approved))
            self.assertEqual(code,0);self.assertEqual(matched["checks"]["calculation-policy"]["status"],"match")

    def test_native_same_sheet_formulas_and_cached_results_batch_policy(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook writer and reader")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);stage=root/"stage";stage.mkdir();reference=root/"approved.xlsx"
            def make(path,mode):
                with xlsxwriter.Workbook(path) as w:
                    w.set_calc_mode(mode)
                    s=w.add_worksheet("Report")
                    s.write_number(0,0,3);s.write_formula(0,1,"=A1*2",None,6)
            make(reference,"auto")
            modes={"exact":"auto","manual":"manual","table":"auto_except_tables"}
            for name,mode in modes.items():make(stage/(name+".xlsx"),mode)
            files=[reference,*sorted(stage.iterdir())];before={f:sha(f) for f in files}
            def sheet_bytes(path):
                with ZipFile(path) as z:return z.read("xl/worksheets/sheet1.xml")
            for f in files:
                self.assertEqual(sheet_bytes(f),sheet_bytes(reference))
                for data_only,wanted in ((False,"=A1*2"),(True,6)):
                    w=openpyxl.load_workbook(f,data_only=data_only)
                    self.assertEqual(w["Report"]["B1"].value,wanted);w.close()
            self.assertTrue(compare(reference,stage/"exact.xlsx")["matches"])
            self.assertEqual(compare(reference,stage/"manual.xlsx")["different"],["calcMode","calcOnSave","fullCalcOnLoad"])
            self.assertEqual(compare(reference,stage/"table.xlsx")["different"],["calcMode"])
            cells=[{"sheet":"Report","cell":"A1","kind":"literal","value":3},
                   {"sheet":"Report","cell":"B1","formula":"=A1*2","value":6}]
            plan={"schema":"batchreceipt.xlsx-batch-review.v1","template_sha256":sha(reference),"sheet":"Report",
                  "policy_cells":[],"checks":["calculation-policy"],
                  "jobs":[{"id":name,"file":name+".xlsx","cells":cells} for name in modes]}
            path=root/"plan.json";path.write_text(json.dumps(plan),encoding="utf8")
            report,code=observe(reference,stage,path,sha(path))
            self.assertEqual(code,1)
            self.assertFalse(report["producer_executed"])
            self.assertEqual([j["checks"] for j in report["jobs"]],
                [{"cells":"match","calculation-policy":"match"},
                 {"cells":"match","calculation-policy":"different"},
                 {"cells":"match","calculation-policy":"different"}])
            proc=subprocess.run([sys.executable,"-B","-m","examples.xlsx_calculation_policy_receipt",
                str(reference),str(stage/"manual.xlsx"),"--require-approved-sha256",sha(reference)],
                capture_output=True,text=True,timeout=20)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["checks"]["calculation-policy"]["status"],"different")
            self.assertEqual(before,{f:sha(f) for f in files})

    def test_native_openpyxl_resave_can_add_calculation_declaration(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook writer and reader")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for mode,expected_keys in (("auto",[]),("manual",["fullCalcOnLoad"]),
                                       ("auto_except_tables",[])):
                with self.subTest(mode=mode):
                    source=root/(mode+".xlsx")
                    delivered=root/(mode+"-resaved.xlsx")
                    with xlsxwriter.Workbook(source) as w:
                        w.set_calc_mode(mode)
                        sheet=w.add_worksheet("Report")
                        sheet.write_number(0,0,3);sheet.write_string(0,1,"ID-001")
                    original_sha=sha(source)
                    book=openpyxl.load_workbook(source)
                    book.save(delivered);book.close()
                    result=compare(source,delivered)
                    self.assertEqual(result["different"],expected_keys)
                    self.assertEqual(result["matches"],not expected_keys)
                    for path in (source,delivered):
                        book=openpyxl.load_workbook(path,read_only=True,data_only=True)
                        self.assertEqual(list(book["Report"].values),[(3,"ID-001")])
                        book.close()
                    if mode=="manual":
                        self.assertNotIn("fullCalcOnLoad",read(source))
                        self.assertIs(read(delivered)["fullCalcOnLoad"],True)
                        self.assertEqual(read(source)["calcMode"],"manual")
                        self.assertEqual(read(delivered)["calcMode"],"manual")
                    self.assertEqual(sha(source),original_sha)
