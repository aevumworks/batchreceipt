import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_batch_review import observe

ROOT=Path(__file__).resolve().parents[1]

def sha(raw):return hashlib.sha256(raw).hexdigest()

class WorkbookBatchTests(unittest.TestCase):
    def test_native_pinned_batch_review_no_producer(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook writer and reader")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage=root/"交付";stage.mkdir();reference=root/"reference.xlsx"
            def create(path,input_value=20,cache=40,edit=True,crop=False):
                with xlsxwriter.Workbook(path) as book:
                    s=book.add_worksheet("Report")
                    s.write_number(1,0,input_value,book.add_format({"locked":False}))
                    s.write_formula(1,1,"=A2*2",book.add_format({"locked":True,"hidden":True}),cache)
                    if edit:s.protect("")
                    s.print_area("A1:A2" if crop else "A1:B2")
            create(reference)
            create(stage/"good.xlsx")
            create(stage/"stale.xlsx",cache=0)
            create(stage/"other.xlsx",input_value=21,cache=42)
            create(stage/"policy.xlsx",edit=False)
            create(stage/"combined.xlsx",cache=0,edit=False,crop=True)
            (stage/"bad.xlsx").write_bytes(b"not an xlsx")
            (stage/"empty.xlsx").touch()
            ids=["good","stale","other","policy","combined","bad","empty","missing"]
            def cells(value):return [{"sheet":"Report","cell":"A2","kind":"literal","value":value},
                                     {"sheet":"Report","cell":"B2","formula":"=A2*2","value":value*2}]
            plan={"schema":"batchreceipt.xlsx-batch-review.v1","template_sha256":sha(reference.read_bytes()),
                  "sheet":"Report","policy_cells":["A2","B2"],"checks":["edit-policy","print-scope"],
                  "jobs":[{"id":i,"file":i+".xlsx","cells":cells(21 if i=="other" else 20)} for i in ids]}
            path=root/"plan.json";path.write_text(json.dumps(plan),encoding="utf8");pin=sha(path.read_bytes())
            before={p.name:sha(p.read_bytes()) for p in stage.iterdir()}
            expected={"good":"match","stale":"different","other":"match","policy":"different",
                      "combined":"different","bad":"unavailable","empty":"different","missing":"different"}
            for optimized in (False,True):
                r=subprocess.run([sys.executable,"-B",*(["-O"] if optimized else []),"-m","examples.xlsx_batch_review",
                                  "--template",str(reference),"--stage",str(stage),"--plan",str(path),
                                  "--require-plan-sha256",pin],cwd=ROOT,capture_output=True,timeout=30)
                self.assertEqual(r.returncode,2,r.stderr)
                report=json.loads(r.stdout);self.assertFalse(report["producer_executed"])
                self.assertEqual({j["id"]:j["status"] for j in report["jobs"]},expected)
                rows={j["id"]:j for j in report["jobs"]}
                self.assertEqual(rows["combined"]["checks"],{"cells":"different","edit-policy":"different","print-scope":"different"})
                self.assertEqual(rows["other"]["checks"]["cells"],"match")
                self.assertEqual(rows["missing"]["inventory"],"missing")
                self.assertEqual(rows["empty"]["inventory"],"empty")
                self.assertEqual(rows["bad"]["checks"],{"cells":"unavailable","edit-policy":"unavailable","print-scope":"unavailable"})
                self.assertEqual(before,{p.name:sha(p.read_bytes()) for p in stage.iterdir()})
            with self.assertRaises(ValueError):observe(reference,stage,path,"0"*64)
            # Wrong or ambiguous file aliases rejected before reading the stage.
            plan["jobs"][1]["file"]="GOOD.xlsx"
            path.write_text(json.dumps(plan),encoding="utf8")
            with self.assertRaises(ValueError):observe(reference,stage,path,sha(path.read_bytes()))
            self.assertEqual(before,{p.name:sha(p.read_bytes()) for p in stage.iterdir()})

    def test_native_validation_batch_compiled_from_csv(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook writer and reader")
        from examples.xlsx_batch_plan_from_csv import compile_plan
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);stage=root/"交付 2026";stage.mkdir()
            reference=root/"approved.xlsx"
            def create(path,kind):
                with xlsxwriter.Workbook(path) as book:
                    s=book.add_worksheet("Report")
                    s.write_number("A2",20)
                    s.write_formula("B2","=A2*2",None,40)
                    if kind!="lost":
                        s.data_validation("A2:A9" if kind=="short" else "A2:A10",
                                          {"validate":"integer","criteria":"between","minimum":1,
                                           "maximum":30 if kind=="limit" else 100})
                        s.data_validation("C2:C10",{"validate":"list","source":["Open","Pending" if kind=="list" else "Closed"]})
            create(reference,"good")
            ids=("good","lost","short","limit","list")
            for name in ids:create(stage/(name+".xlsx"),name)
            # An independent reader confirms all selected cells are identical.
            for path in [reference,*stage.iterdir()]:
                for cached in (False,True):
                    w=openpyxl.load_workbook(path,data_only=cached)
                    self.assertEqual((w["Report"]["A2"].value,w["Report"]["B2"].value),
                                     (20,40 if cached else "=A2*2"))
                    w.close()
            raw=("id,file,cell,kind,value,formula\n"+"".join(
                f"{name},{name}.xlsx,A2,literal,20,\n{name},{name}.xlsx,B2,formula,40,=A2*2\n" for name in ids)).encode()
            plan=compile_plan(raw,sha(raw),sha(reference.read_bytes()),"Report",["validation"],[])
            path=root/"plan.json";path.write_bytes(plan)
            before={p:sha(p.read_bytes()) for p in [reference,*stage.iterdir()]}
            for optimized in (False,True):
                r=subprocess.run([sys.executable,"-B",*(["-O"] if optimized else []),"-m","examples.xlsx_batch_review",
                                  "--template",str(reference),"--stage",str(stage),"--plan",str(path),
                                  "--require-plan-sha256",sha(plan)],cwd=ROOT,capture_output=True,timeout=30)
                self.assertEqual(r.returncode,1,r.stderr)
                report=json.loads(r.stdout)
                self.assertFalse(report["producer_executed"])
                self.assertEqual({j["id"]:j["checks"] for j in report["jobs"]},
                                 {name:{"cells":"match","validation":"match" if name=="good" else "different"} for name in ids})
            self.assertEqual(before,{p:sha(p.read_bytes()) for p in before})
            # An absent reference rule is not evidence of a valid check.
            no_rule=stage/"lost.xlsx"
            plan=compile_plan(raw,sha(raw),sha(no_rule.read_bytes()),"Report",["validation"],[])
            path.write_bytes(plan)
            report,code=observe(no_rule,stage,path,sha(plan))
            self.assertEqual(code,2)
            self.assertTrue(all(j["checks"]["validation"]=="unavailable" for j in report["jobs"]))
