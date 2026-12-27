import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.xlsx_filter_receipt import compare


@unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),"optional spreadsheet dependencies")
class FilterReceiptTests(unittest.TestCase):
    def test_native_same_values_different_filter_declarations(self):
        import openpyxl as ox
        import pandas as pd
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            a,b,c,d,e,f=(p/x for x in ("approved.xlsx","saved.xlsx","range.xlsx","criteria.xlsx","export.xlsx","reordered.xlsx"))
            w=ox.Workbook();s=w.active;s.title="Report"
            s.append(["ID","Status","Count"])
            for i,status in enumerate(("Ready","Hold","Ready","Hold","Ready","Done"),1):
                s.append([f"R{i}",status,i])
            s.auto_filter.ref="A1:C7";s.auto_filter.add_filter_column(1,["Ready","Hold"])
            w.create_sheet("Other");w.save(a);w.close()
            w=ox.load_workbook(a);w.save(b)
            w["Report"].auto_filter.ref="A1:C4";w.save(c);w.close()
            w=ox.load_workbook(a);w["Report"].auto_filter.filterColumn[0].filters.filter=["Done","Hold"];w.save(d);w.close()
            original=pd.read_excel(a,sheet_name="Report")
            original.to_excel(e,sheet_name="Report",index=False,engine="openpyxl")
            w=ox.load_workbook(a);w.move_sheet("Other",offset=-1)
            w["Report"].auto_filter.filterColumn[0].filters.filter=["Hold","Ready"];w.save(f);w.close()
            snapshots={x:x.read_bytes() for x in (a,b,c,d,e,f)}
            for x in (b,c,d,e,f):pd.testing.assert_frame_equal(original,pd.read_excel(x,sheet_name="Report"))
            self.assertEqual((len(original),int(original.Count.sum())),(6,21))
            for x,states,code in ((b,("same","same"),0),(c,("changed","same"),1),
                    (d,("same","changed"),1),(e,("missing","missing"),1),(f,("same","same"),0)):
                proc=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_filter_receipt",str(a),str(x),"--sheet","Report"],capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                text=proc.stdout.decode()
                self.assertNotIn("Ready",text);self.assertNotIn("Hold",text);self.assertNotIn("Done",text)
                report=json.loads(text)
                self.assertEqual((report["range_status"],report["criteria_status"]),states)
                self.assertEqual(report,compare(a,x,"Report"))
            self.assertEqual(snapshots,{x:x.read_bytes() for x in snapshots})
            # Unsupported criteria and malformed column location must not pass.
            from xml.etree import ElementTree as ET
            from examples.xlsx_merge_receipt import S,tag
            for i in range(2):
                bad=p/f"bad{i}.xlsx"
                with ZipFile(a) as src,ZipFile(bad,"w") as dst:
                    for name in src.namelist():
                        raw=src.read(name)
                        if name=="xl/worksheets/sheet1.xml":
                            root=ET.fromstring(raw)
                            col=root.find(f"{tag(S,'autoFilter')}/{tag(S,'filterColumn')}")
                            if i==0:col[0].tag=tag(S,"customFilters")
                            else:col.set("colId","9")
                            raw=ET.tostring(root,encoding="utf-8")
                        dst.writestr(name,raw)
                with self.assertRaises(ValueError):compare(a,bad,"Report")
            with self.assertRaises(ValueError):compare(e,a,"Report")

    @unittest.skipUnless(importlib.util.find_spec("xlsxwriter"),"optional XlsxWriter")
    def test_native_cross_writer_schema_defaults(self):
        import openpyxl as ox
        import pandas as pd
        import xlsxwriter
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);a=p/"openpyxl.xlsx";b=p/"xlsxwriter.xlsx";c=p/"changed.xlsx"
            rows=[["ID","Status"],["A","Ready"],["B","Hold"]]
            w=ox.Workbook();s=w.active;s.title="Report"
            for row in rows:s.append(row)
            s.auto_filter.ref="A1:B3";s.auto_filter.add_filter_column(1,["Ready"]);w.save(a);w.close()
            w=xlsxwriter.Workbook(b);s=w.add_worksheet("Report")
            for i,row in enumerate(rows):s.write_row(i,0,row)
            s.autofilter("A1:B3");s.filter_column_list("B",["Ready"]);w.close()
            pd.testing.assert_frame_equal(pd.read_excel(a),pd.read_excel(b))
            self.assertFalse(compare(a,b,"Report")["matches"])
            report=compare(a,b,"Report",normalize_defaults=True)
            self.assertTrue(report["matches"]);self.assertFalse(report["literal_declarations_match"])
            # Explicit true is not the false default; same data, different declaration.
            w=ox.load_workbook(a);w["Report"].auto_filter.filterColumn[0].hiddenButton=True;w.save(c);w.close()
            self.assertFalse(compare(a,c,"Report",normalize_defaults=True)["matches"])
            w=ox.load_workbook(a);w["Report"].auto_filter.filterColumn[0].filters.blank=True;w.save(c);w.close()
            self.assertFalse(compare(a,c,"Report",normalize_defaults=True)["matches"])
            # Explicit spelling of equivalent booleans is normalized, not ignored.
            with ZipFile(a) as src,ZipFile(c,"w") as dst:
                for name in src.namelist():
                    raw=src.read(name)
                    if name=="xl/worksheets/sheet1.xml":
                        raw=raw.replace(b'hiddenButton="0"',b'hiddenButton="false"').replace(b'showButton="1"',b'showButton="true"').replace(b'blank="0"',b'blank="false"')
                    dst.writestr(name,raw)
            self.assertTrue(compare(a,c,"Report",normalize_defaults=True)["matches"])
            proc=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_filter_receipt",str(a),str(b),"--sheet","Report","--normalize-defaults"],capture_output=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),report)
