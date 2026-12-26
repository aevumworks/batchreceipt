import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_link_receipt import compare

HAS_OPENPYXL=importlib.util.find_spec("openpyxl") is not None
HAS_PANDAS=importlib.util.find_spec("pandas") is not None


class LinkReceiptTests(unittest.TestCase):
    def test_redacted_issues_and_reordering(self):
        source={"a":(2,"open",("https://example.invalid/a",None)),"b":(3,"open",(None,"Sheet2!A1"))}
        self.assertTrue(compare(source,{"b":(2,*source["b"][1:]),"a":(3,*source["a"][1:])})["matches"])
        r=compare(source,{"a":(2,"open",("https://example.invalid/other",None)),"b":(3,"open",None)})
        self.assertEqual([v["fields"] for v in r["issues"]],[["target"],["hyperlink_presence"]])
        self.assertNotIn("example.invalid",json.dumps(r))
        with self.assertRaises(ValueError): compare({"a":(2,"open",None)}, {})

    @unittest.skipUnless(HAS_OPENPYXL and HAS_PANDAS,"requires openpyxl and pandas")
    def test_actual_xlsx_visible_cells_survive_link_loss(self):
        import openpyxl,pandas as pd
        from openpyxl.worksheet.hyperlink import Hyperlink
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); ref=root/"source.xlsx"
            wb=openpyxl.Workbook(); ws=wb.active; ws.title="Report"
            wb.create_sheet("Detail")
            ws.append(["id","link"]); ws.append(["001","Open report"]); ws.append(["002","Open detail"])
            ws["B2"].hyperlink="https://example.invalid/report-v2"
            ws["B3"].hyperlink=Hyperlink(ref="B3",location="Detail!A1")
            wb.save(ref); wb.close()
            variants={}
            for name in ("exact","target","location","removed","formula"):
                dst=root/(name+".xlsx")
                book=openpyxl.load_workbook(ref); sheet=book["Report"]
                if name=="target": sheet["B2"].hyperlink="https://example.invalid/report-v1"
                if name=="location": sheet["B3"].hyperlink=Hyperlink(ref="B3",location="Detail!A2")
                if name=="removed": sheet["B2"].hyperlink=None
                if name=="formula": sheet["B2"]='=HYPERLINK("https://example.invalid/report-v2","Open report")'
                book.save(dst); book.close(); variants[name]=dst
            # An ordinary real spreadsheet value roundtrip drops these two stored hyperlinks.
            df=pd.read_excel(ref,sheet_name="Report",dtype=str)
            dst=root/"dataframe.xlsx"; df.to_excel(dst,sheet_name="Report",index=False)
            variants["dataframe"]=dst
            for name,variant in variants.items():
                if name!="formula":
                    self.assertTrue(pd.read_excel(variant,sheet_name="Report",dtype=str).equals(df))
                p=subprocess.run([sys.executable,"-m","examples.xlsx_link_receipt",ref,variant,
                    "--sheet","Report","--key-column","1","--link-column","2","--first-row","2","--last-row","3"],
                    capture_output=True,text=True,timeout=30)
                code={"exact":0,"formula":2}.get(name,1)
                self.assertEqual(p.returncode,code,p.stderr)
                if code!=2:
                    result=json.loads(p.stdout)
                    self.assertNotIn("example.invalid",p.stdout)
                    expected={"target":[["target"]],"location":[["location"]],
                              "removed":[["hyperlink_presence"]],
                              "dataframe":[["hyperlink_presence"],["hyperlink_presence"]],"exact":[]}[name]
                    self.assertEqual([i["fields"] for i in result["issues"]],expected)
