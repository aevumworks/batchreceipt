import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
import xml.etree.ElementTree as ET
import json
import subprocess
import sys

from xlsx_formula_cache_receipt import review


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("openpyxl","xlsxwriter")),
                     "optional XLSX dependencies unavailable")
class FormulaCacheTests(unittest.TestCase):
    def test_actual_writers_identical_formula_different_cache(self):
        import openpyxl
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,value,formula in [("correct",5,"=SUM(A1:A2)"),("default",None,"=SUM(A1:A2)"),
                                       ("stale",9,"=SUM(A1:A2)"),("changed",5,"=A1+A2")]:
                with xlsxwriter.Workbook(root/f"{name}.xlsx") as w:
                    s=w.add_worksheet("Data")
                    s.write_number("A1",2);s.write_number("A2",3)
                    if value is None:s.write_formula("B1",formula)
                    else:s.write_formula("B1",formula,None,value)
            w=openpyxl.load_workbook(root/"correct.xlsx")
            w["Data"]["C1"]="unrelated"
            w.save(root/"resaved.xlsx");w.close()
            expected=[{"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5}]
            contract=root/"expected.json";contract.write_text(json.dumps(expected))
            ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for name,formula,cache,raw in [
                ("correct","matched","matched","5"),("default","matched","different","0"),
                ("stale","matched","different","9"),("resaved","matched","missing",None),
                ("changed","different","matched","5")]:
                path=root/f"{name}.xlsx";before=path.read_bytes()
                r=review(path,expected)
                self.assertEqual((r["cells"][0]["formula"],r["cells"][0]["cache"]),(formula,cache))
                with zipfile.ZipFile(path) as z:
                    v=ET.fromstring(z.read("xl/worksheets/sheet1.xml")).find(".//m:c[@r='B1']/m:v",ns)
                    self.assertEqual(v.text if v is not None else None,raw)
                proc=subprocess.run([sys.executable,str(Path(__file__).with_name("xlsx_formula_cache_receipt.py")),
                                     str(path),str(contract)],capture_output=True,text=True)
                self.assertEqual(proc.returncode,0 if name=="correct" else 1,proc.stderr)
                self.assertEqual(path.read_bytes(),before)
            with self.assertRaises(ValueError): review(root/"correct.xlsx",expected*2)
            with self.assertRaises(ValueError): review(root/"correct.xlsx",[{**expected[0],"value":True}])

    def test_declared_literal_inputs_reject_stale_formula_cache(self):
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name,input_value in (("correct",2),("stale_input",20),("formula_input",None)):
                with xlsxwriter.Workbook(root/f"{name}.xlsx") as w:
                    s=w.add_worksheet("Data")
                    if input_value is None:
                        s.write_formula("A1","=1+1",None,2)
                    else:
                        s.write_number("A1",input_value)
                    s.write_number("A2",3)
                    s.write_formula("B1","=SUM(A1:A2)",None,5)
            formula=[{"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5}]
            full=[{"kind":"literal","sheet":"Data","cell":"A1","value":2},
                  {"kind":"literal","sheet":"Data","cell":"A2","value":3}]+formula
            for name,status in (("correct","matched"),("stale_input","different"),("formula_input","not_literal")):
                path=root/f"{name}.xlsx"
                self.assertTrue(review(path,formula)["matched"])
                r=review(path,full)
                self.assertEqual(r["cells"][0]["literal"],status)
                self.assertEqual(r["matched"],name=="correct")
                contract=root/"expected.json";contract.write_text(json.dumps(full))
                proc=subprocess.run([sys.executable,str(Path(__file__).with_name("xlsx_formula_cache_receipt.py")),
                                     str(path),str(contract)],capture_output=True,text=True)
                self.assertEqual(proc.returncode,0 if name=="correct" else 1,proc.stderr)
            for invalid in ({"kind":"other","sheet":"Data","cell":"A1","value":2},
                            {"kind":"literal","sheet":"Data","cell":"A1","value":2,"formula":"=1"}):
                with self.assertRaises(ValueError): review(root/"correct.xlsx",[invalid])
