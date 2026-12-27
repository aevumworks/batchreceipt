import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_formula_cache_receipt import review


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("openpyxl","xlsxwriter","pandas")),
                     "optional native XLSX writer dependencies")
class LiteralTextReceiptTests(unittest.TestCase):
    def test_actual_excel_writers_preserve_spelling_but_change_cell_kind(self):
        import openpyxl as ox
        import pandas as pd
        import xlsxwriter as xw
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);values=["=1+1","#N/A","001","中文"]
            files={n:root/(n+".xlsx") for n in ("literal","openpyxl","xlsxwriter","pandas","xlsxwriter_literal","pandas_literal","changed","missing")}
            for n,explicit in (("literal",True),("openpyxl",False),("changed",True),("missing",True)):
                w=ox.Workbook();s=w.active;s.title="Data"
                for i,value in enumerate(values,1):
                    if n=="missing" and i==1:continue
                    cell=s.cell(i,1,value if n!="changed" or i!=1 else "=2+2")
                    if explicit:cell.data_type="s"
                w.save(files[n]);w.close()
            with xw.Workbook(files["xlsxwriter"]) as w:
                s=w.add_worksheet("Data")
                for i,v in enumerate(values):s.write(i,0,v)
            pd.DataFrame(values).to_excel(files["pandas"],sheet_name="Data",index=False,header=False,engine="xlsxwriter")
            with xw.Workbook(files["xlsxwriter_literal"]) as w:
                s=w.add_worksheet("Data")
                for i,v in enumerate(values):s.write_string(i,0,v)
            pd.DataFrame(values).to_excel(files["pandas_literal"],sheet_name="Data",index=False,header=False,
                                          engine="xlsxwriter",engine_kwargs={"options":{"strings_to_formulas":False}})
            plan=[{"kind":"literal-text","sheet":"Data","cell":f"A{i}","value":v} for i,v in enumerate(values,1)]
            expected=root/"expected.json";expected.write_text(json.dumps(plan),encoding="utf-8")
            before={n:p.read_bytes() for n,p in files.items()}
            statuses={
                "literal":["matched"]*4,
                "xlsxwriter_literal":["matched"]*4,
                "pandas_literal":["matched"]*4,
                "openpyxl":["not_literal_text","not_literal_text","matched","matched"],
                "xlsxwriter":["not_literal_text","matched","matched","matched"],
                "pandas":["not_literal_text","matched","matched","matched"],
                "changed":["different","matched","matched","matched"],
                "missing":["missing","matched","matched","matched"],
            }
            for n,path in files.items():
                w=ox.load_workbook(path,read_only=True,data_only=False,keep_links=False)
                try:
                    if n in ("literal","openpyxl","xlsxwriter","pandas","xlsxwriter_literal","pandas_literal"):
                        self.assertEqual([w["Data"][f"A{i}"].value for i in range(1,5)],values)
                finally:w.close()
                r=subprocess.run([sys.executable,"-m","examples.xlsx_formula_cache_receipt",str(path),str(expected)],capture_output=True)
                self.assertEqual(r.returncode,0 if all(x=="matched" for x in statuses[n]) else 1,r.stderr)
                report=json.loads(r.stdout)
                self.assertEqual([c["literal_text"] for c in report["cells"]],statuses[n])
                self.assertEqual(report,review(path,plan))
            self.assertEqual(before,{n:p.read_bytes() for n,p in files.items()})
            for wrong in (True,5,""):
                with self.assertRaises(ValueError):review(files["literal"],[{**plan[0],"value":wrong}])
            with self.assertRaises(ValueError):review(files["literal"],[{**plan[0],"formula":"=1+1"}])


if __name__=="__main__":unittest.main()
