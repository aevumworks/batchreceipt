import hashlib,json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from examples.xlsx_filter_bounds import column,expected,review
from examples.xlsx_merge_receipt import rectangle

class FilterBoundsTests(unittest.TestCase):
    def test_all_excel_columns(self):
        for i in range(1,16385):
            c=column(i)
            self.assertEqual(rectangle(f"{c}1:{c}2"),(i,1,i,2))
        self.assertEqual([column(i) for i in (26,27,52,53,702,703,16384)],
                         ["Z","AA","AZ","BA","ZZ","AAA","XFD"])
        for i in (0,16385,True):
            with self.assertRaises(ValueError):column(i)
    def test_pinned_literal_plan_and_wrong_range(self):
        plan={"sheet":"Report","start_row":4,"start_col":25,"data_rows":2,"columns":2}
        self.assertEqual(expected(plan),"Z5:AA7")
        for patch in ({"data_rows":0},{"start_col":16384},{"start_row":1048576},{"columns":True}):
            with self.assertRaises(ValueError):expected({**plan,**patch})
        s="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        p="http://schemas.openxmlformats.org/package/2006/relationships"
        with TemporaryDirectory() as td:
            root=Path(td);raw=json.dumps(plan).encode();pin=hashlib.sha256(raw).hexdigest()
            for idx,ref,status in [(0,"Z5:AA7","matched"),(1,"Z5:BA7","different"),
                                  (2,"XFD5:XFE7","invalid"),(3,None,"missing")]:
                path=root/f"case{idx}.xlsx"
                with ZipFile(path,"w") as z:
                    z.writestr("xl/workbook.xml",f'<workbook xmlns="{s}" xmlns:r="{r}"><sheets><sheet name="Report" r:id="r1"/></sheets></workbook>')
                    z.writestr("xl/_rels/workbook.xml.rels",f'<Relationships xmlns="{p}"><Relationship Id="r1" Type="{r}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
                    elem=f'<autoFilter ref="{ref}"/>' if ref else ""
                    z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{s}">{elem}</worksheet>')
                before=path.read_bytes();result=review(path,raw,pin)
                self.assertEqual(result["range_status"],status)
                self.assertEqual(result["matched"],status=="matched")
                self.assertEqual(path.read_bytes(),before)
                with self.assertRaises(ValueError):review(path,raw,"0"*64)
