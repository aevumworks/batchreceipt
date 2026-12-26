import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.xlsx_merge_receipt import compare,read,rectangle


class MergeReceiptTests(unittest.TestCase):
    def test_range_bounds(self):
        self.assertEqual(rectangle("A2:XFD1048576"),(1,2,16384,1048576))
        for bad in ("A2:A2","A3:A2","XFE1:XFE2","A1:A1048577","A0:A2","A1","A1:B2:"):
            with self.assertRaises(ValueError):rectangle(bad)

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_same_values_different_merges(self):
        import openpyxl
        import pandas as pd
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            files=[]
            for i,merge in enumerate(("A2:A3",None,"A2:A4")):
                path=root/f"{i}.xlsx";files.append(path)
                book=openpyxl.Workbook();sheet=book.active;sheet.title="Report"
                for row in (["group","item"],["G","a"],[None,"b"],[None,"c"]):
                    sheet.append(row)
                if merge:sheet.merge_cells(merge)
                # Unrelated sheet's merges do not affect the chosen range scope.
                second=book.create_sheet("Other")
                if i==1:second.merge_cells("A1:B1")
                book.save(path);book.close()
                self.assertEqual(read(path,"Report"),{merge} if merge else set())
            frames=[pd.read_excel(p,sheet_name="Report") for p in files]
            for other in frames[1:]:pd.testing.assert_frame_equal(frames[0],other)
            before={p:p.read_bytes() for p in files}
            expected=[(0,[],[]),(1,["A2:A3"],[]),(1,["A2:A3"],["A2:A4"])]
            script=Path(__file__).with_name("xlsx_merge_receipt.py")
            for path,(code,missing,added) in zip(files,expected):
                proc=subprocess.run([sys.executable,str(script),str(files[0]),str(path),"--sheet","Report"],
                                    capture_output=True,text=True,timeout=10)
                self.assertEqual(proc.returncode,code,proc.stderr)
                report=json.loads(proc.stdout)
                self.assertEqual((report["missing_ranges"],report["added_ranges"]),(missing,added))
            self.assertEqual({p:p.read_bytes() for p in files},before)
            malformed=root/"overlap.xlsx"
            with ZipFile(files[0]) as original,ZipFile(malformed,"w") as target:
                for name in original.namelist():
                    raw=original.read(name)
                    if name=="xl/worksheets/sheet1.xml":
                        raw=raw.replace(b'<mergeCells count="1">',b'<mergeCells count="2">').replace(
                            b'</mergeCells>',b'<mergeCell ref="A3:B3"/></mergeCells>')
                    target.writestr(name,raw)
            with self.assertRaises(ValueError):read(malformed,"Report")
            with self.assertRaises(ValueError):read(files[0],"missing")

    @unittest.skipUnless(importlib.util.find_spec("xlsxwriter"),"optional native XlsxWriter")
    def test_native_relative_relationship_target(self):
        import xlsxwriter
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"relative.xlsx"
            book=xlsxwriter.Workbook(p)
            sheet=book.add_worksheet("Report")
            sheet.merge_range("A2:A3","G")
            book.close()
            self.assertEqual(read(p,"Report"),{"A2:A3"})
