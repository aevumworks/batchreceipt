import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from examples.xlsx_navigation_receipt import compare, read


class NavigationReceiptTests(unittest.TestCase):
    def test_defaults_and_invalid_declarations(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            def make(name, sheets, view):
                dest = p / name
                with ZipFile(dest, "w") as z:
                    z.writestr("xl/workbook.xml", '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><bookViews>'
                               + view + '</bookViews><sheets>' + sheets + '</sheets></workbook>')
                return dest
            s = '<sheet name="Report"/><sheet name="Archive" state="hidden"/>'
            a = make("a.xlsx", s, '<workbookView/>')
            b = make("b.xlsx", s.replace('name="Report"', 'name="Report" state="visible"'), '<workbookView activeTab="0"/>')
            self.assertTrue(compare(a,b)["matches"])
            for n, (sheets, view) in enumerate(((s, '<workbookView activeTab="1"/>'),
                                               (s, '<workbookView activeTab="2"/>'),
                                               (s, '<workbookView/><workbookView/>'),
                                               (s.replace("Archive","REPORT"), '<workbookView/>'),
                                               (s.replace("hidden","unknown"), '<workbookView/>'))):
                with self.subTest(n=n), self.assertRaises(ValueError):
                    read(make(f"bad{n}.xlsx", sheets, view))

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_equal_sheet_data_different_navigation(self):
        import openpyxl as ox
        import pandas as pd
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = {n:root/f"{n}.xlsx" for n in ("original","saved","hidden","veryhidden","active","order")}
            w = ox.Workbook()
            w.active.title = "Report"
            for n in ("Archive","Notes"): w.create_sheet(n)
            for sh in w:
                sh.append(["ID","Amount"])
                sh.append([sh.title+"-1",10])
                sh.append([sh.title+"-2",20])
            w.active=0; w.save(files["original"]); w.close()
            for n in ("saved","hidden","veryhidden","active","order"):
                w=ox.load_workbook(files["original"])
                if n=="hidden": w["Archive"].sheet_state="hidden"
                if n=="veryhidden": w["Archive"].sheet_state="veryHidden"
                if n=="active": w.active=1
                if n=="order":
                    w.move_sheet("Archive",offset=-1)
                    w.active=w["Report"]
                w.save(files[n]); w.close()
            base = pd.read_excel(files["original"], sheet_name=None)
            before = {n:p.read_bytes() for n,p in files.items()}
            for n, expected in (("saved",[]),("hidden",["visibility"]),("veryhidden",["visibility"]),
                                ("active",["active_sheet"]),("order",["order"])):
                actual=pd.read_excel(files[n],sheet_name=None)
                self.assertEqual(set(base),set(actual))
                for key in base: pd.testing.assert_frame_equal(base[key],actual[key])
                r=subprocess.run([sys.executable,"-m","examples.xlsx_navigation_receipt",
                                  str(files["original"]),str(files[n])],capture_output=True)
                self.assertEqual(r.returncode,int(bool(expected)),r.stderr)
                self.assertEqual(json.loads(r.stdout)["different"],expected)
            self.assertEqual(before,{n:p.read_bytes() for n,p in files.items()})
            self.assertEqual(compare(files["hidden"],files["veryhidden"])["different"],["visibility"])


if __name__=="__main__":
    unittest.main()
