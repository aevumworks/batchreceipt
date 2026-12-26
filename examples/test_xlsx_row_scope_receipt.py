import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_row_scope_receipt import compare,source_ids,csv_ids

HAS_OPENPYXL=importlib.util.find_spec("openpyxl") is not None
HAS_PANDAS=importlib.util.find_spec("pandas") is not None


class RowScopeTests(unittest.TestCase):
    def test_explicit_selection_and_wrong_membership(self):
        src={"A":(2,False),"B":(3,True),"C":(4,False)}
        self.assertTrue(compare(src,{"C":1,"A":2},"not-hidden")["matches"])
        r=compare(src,{"A":1,"B":2},"not-hidden")
        self.assertEqual(r["missing_xlsx_rows"],[4])
        self.assertEqual(r["excluded_hidden_xlsx_rows_delivered"],[3])
        self.assertEqual(r["unexpected_csv_records"],[2])
        self.assertFalse(r["matches"])

    def test_duplicate_csv_ids_and_width_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"bad.csv"
            for value in ("id\nA\nA\n","id,other\nA\n","id,id\nA,B\n"):
                path.write_text(value)
                with self.assertRaises(ValueError):
                    csv_ids(path,"id")

    @unittest.skipUnless(HAS_OPENPYXL and HAS_PANDAS,"requires openpyxl and pandas")
    def test_native_pandas_exports_hidden_rows(self):
        import openpyxl,pandas as pd
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); xlsx=root/"approved.xlsx"; all_csv=root/"all.csv"; selected=root/"selected.csv"
            wb=openpyxl.Workbook(); ws=wb.active; ws.title="Report"
            ws.append(["id","value"])
            for n in range(1,7):
                ws.append([f"ID-{n}",n])
            for row in (3,5,7): ws.row_dimensions[row].hidden=True
            wb.save(xlsx); wb.close()
            df=pd.read_excel(xlsx,sheet_name="Report",dtype=str)
            df.to_csv(all_csv,index=False)
            # Independent authored expected visible physical rows 2,4,6.
            selected.write_text("id\nID-1\nID-3\nID-5\n")
            cmd=[sys.executable,"-m","examples.xlsx_row_scope_receipt",str(xlsx)]
            def run(path,policy):
                p=subprocess.run(cmd+[str(path),"--sheet","Report","--xlsx-column","1",
                    "--first-row","2","--last-row","7","--csv-column","id","--selection",policy],
                    capture_output=True,text=True,timeout=30)
                return p.returncode,json.loads(p.stdout)
            self.assertEqual(len(df),6)
            self.assertEqual(run(all_csv,"all")[0],0)
            code,r=run(all_csv,"not-hidden")
            self.assertEqual(code,1)
            self.assertEqual(r["excluded_hidden_xlsx_rows_delivered"],[3,5,7])
            self.assertEqual(r["unexpected_csv_records"],[2,4,6])
            self.assertEqual(run(selected,"not-hidden")[0],0)
            self.assertEqual(run(selected,"all")[0],1)
            self.assertEqual(set(source_ids(xlsx,"Report",1,2,7)),set(csv_ids(all_csv,"id")))
