import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from examples.xlsx_table_binding_receipt import compare

@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("openpyxl","pandas","xlsxwriter")),"native workbook writers required")
class TableBindingTests(unittest.TestCase):
    def test_native_equal_cell_values_different_table_binding(self):
        import openpyxl as ox
        from openpyxl.worksheet.table import Table
        import pandas as pd
        import xlsxwriter
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            a,b,c,d,e,f,g,h=[p/(name+".xlsx") for name in ("approved","saved","range","rename","export","other_writer","declared_column","totals_row")]
            rows=[["Code","Amount"],["P1",10],["P2",20],["P3",30]]
            w=ox.Workbook();s=w.active;s.title="Report"
            for row in rows:s.append(row)
            s.add_table(Table(displayName="Parts",ref="A1:B4"));w.save(a);w.close()
            w=ox.load_workbook(a);w.save(b);w["Report"].tables["Parts"].ref="A1:B3";w["Report"].tables["Parts"].autoFilter.ref="A1:B3";w.save(c);w.close()
            w=ox.load_workbook(a);del w["Report"].tables["Parts"];w["Report"].add_table(Table(displayName="Renamed",ref="A1:B4"));w.save(d);w.close()
            frame=pd.read_excel(a);frame.to_excel(e,sheet_name="Report",index=False)
            w=xlsxwriter.Workbook(f);s=w.add_worksheet("Report")
            for i,row in enumerate(rows):s.write_row(i,0,row)
            s.add_table("A1:B4",{"name":"Parts","columns":[{"header":"Code"},{"header":"Amount"}]});w.close()
            w=ox.load_workbook(a);w["Report"].tables["Parts"].tableColumns[1].name="RenamedColumn";w.save(g);w.close()
            w=ox.load_workbook(a);table=w["Report"].tables["Parts"];table.totalsRowCount=1;table.totalsRowShown=True;table.autoFilter.ref="A1:B3";w.save(h);w.close()
            snapshots={x:x.read_bytes() for x in (a,b,c,d,e,f,g,h)}
            for x in (b,c,d,e,f,g,h):pd.testing.assert_frame_equal(frame,pd.read_excel(x))
            for path,status,present,scope in [(b,0,True,"same"),(c,1,True,"changed"),(d,1,False,"missing"),(e,1,False,"missing"),(f,0,True,"same"),(g,1,True,"same"),(h,1,True,"same")]:
                proc=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_table_binding_receipt",
                    str(a),str(path),"--sheet","Report","--table","Parts"],capture_output=True,timeout=15)
                self.assertEqual(proc.returncode,status,proc.stderr)
                result=json.loads(proc.stdout);self.assertEqual(result,compare(a,path,"Report","Parts"))
                self.assertEqual(result["range_status"],scope);self.assertEqual(result["table_present"],present)
                self.assertNotIn("Amount",proc.stdout.decode())
                if path==g:self.assertEqual(result["column_status"],"changed")
                if path==h:self.assertEqual(result["row_role_status"],"changed")
            # Actual native reader observes the altered declared semantics.
            for path,expected in [(a,("A1:B4","Amount",None)),(c,("A1:B3","Amount",None)),
                    (g,("A1:B4","RenamedColumn",None)),(h,("A1:B4","Amount",1))]:
                w=ox.load_workbook(path);table=w["Report"].tables["Parts"]
                self.assertEqual((table.ref,table.tableColumns[1].name,table.totalsRowCount),expected);w.close()
            for idx in range(3):
                bad=p/f"bad{idx}.xlsx"
                with ZipFile(a) as src,ZipFile(bad,"w") as dst:
                    for name in src.namelist():
                        raw=src.read(name)
                        if idx==0 and name=="xl/worksheets/_rels/sheet1.xml.rels":
                            raw=raw.replace(b"/xl/tables/table1.xml",b"https://example.invalid/table.xml")
                        if idx==1 and name=="xl/tables/table1.xml":
                            raw=raw.replace(b'id="2" name="Amount"',b'id="1" name="Amount"')
                        if idx==2 and name=="xl/tables/table1.xml":
                            raw=raw.replace(b'tableColumns count="2"',b'tableColumns count="1"')
                        dst.writestr(name,raw)
                proc=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_table_binding_receipt",
                    str(a),str(bad),"--sheet","Report","--table","Parts"],capture_output=True,timeout=15)
                self.assertEqual(proc.returncode,2,proc.stderr);self.assertEqual(proc.stdout,b"")
            self.assertEqual(snapshots,{x:x.read_bytes() for x in snapshots})
            with self.assertRaises(ValueError):compare(e,a,"Report","Parts")
