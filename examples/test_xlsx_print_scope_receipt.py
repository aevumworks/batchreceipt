import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from examples.xlsx_print_scope_receipt import compare


class PrintScopeTests(unittest.TestCase):
    def test_declaration_scope_and_ambiguous_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def book(name, declarations):
                dest = root / name
                raw = ('<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       '<sheets><sheet name="Report"/><sheet name="Other"/></sheets>'
                       '<definedNames>' + declarations + '</definedNames></workbook>')
                with ZipFile(dest, "w") as archive:
                    archive.writestr("xl/workbook.xml", raw)
                return dest
            rule = '<definedName name="_xlnm.Print_Area" localSheetId="0">Report!$A$1:$B$7</definedName>'
            a = book("a.xlsx", rule)
            b = book("b.xlsx", rule + rule.replace('localSheetId="0"', 'localSheetId="1"'))
            self.assertTrue(compare(a, b, "Report")["matches"])
            self.assertEqual(compare(a, book("empty.xlsx", ""), "Report")["different"], ["print_area"])
            for i, bad in enumerate((rule + rule, rule.replace(' localSheetId="0"', ''),
                                     rule.replace('localSheetId="0"', 'localSheetId="-1"'),
                                     rule.replace('localSheetId="0"', 'localSheetId="2"'))):
                with self.subTest(i=i), self.assertRaises(ValueError):
                    compare(a, book(f"bad{i}.xlsx", bad), "Report")

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_same_values_different_print_declaration(self):
        import openpyxl as ox
        import pandas as pd
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            a, b, c, d, e = (p / name for name in
                              ("approved.xlsx", "saved.xlsx", "cropped.xlsx", "export.xlsx", "reordered.xlsx"))
            w = ox.Workbook(); s = w.active; s.title = "Report"
            s.append(["ID", "Amount"])
            for i in range(1, 7):
                s.append([f"R{i:02}", i * 10])
            s.print_area = "A1:B7"; s.print_title_rows = "1:1"
            w.create_sheet("Other").print_area = "A1:A2"
            w.save(a); w.close()
            w = ox.load_workbook(a); w.save(b)
            w["Report"].print_area = "A1:B4"; w.save(c); w.close()
            w = ox.load_workbook(a); w.move_sheet("Other", offset=-1); w.save(e); w.close()
            original = pd.read_excel(a, sheet_name="Report")
            original.to_excel(d, sheet_name="Report", index=False, engine="openpyxl")
            before = {x: x.read_bytes() for x in (a, b, c, d, e)}
            for x in (b, c, d, e):
                pd.testing.assert_frame_equal(original, pd.read_excel(x, sheet_name="Report"))
            self.assertEqual(len(original), 6)
            self.assertEqual(original.Amount.sum(), 210)
            for x, expected in ((b, []), (c, ["print_area"]),
                                (d, ["print_area", "print_titles"]), (e, [])):
                r = subprocess.run([sys.executable, "-m", "examples.xlsx_print_scope_receipt",
                                    str(a), str(x), "--sheet", "Report"], capture_output=True)
                self.assertEqual(r.returncode, int(bool(expected)), r.stderr)
                self.assertEqual(json.loads(r.stdout)["different"], expected)
            self.assertEqual(before, {x: x.read_bytes() for x in before})
            with self.assertRaises(ValueError):
                compare(d, a, "Report")
            with self.assertRaises(ValueError):
                compare(a, b, "Missing")
            malformed = p / "bad.xlsx"
            with ZipFile(a) as src, ZipFile(malformed, "w") as dst:
                for name in src.namelist():
                    raw = src.read(name)
                    if name == "xl/workbook.xml":
                        raw = raw.replace(b'localSheetId="0"', b'localSheetId="99"')
                    dst.writestr(name, raw)
            with self.assertRaises(ValueError):
                compare(a, malformed, "Report")


if __name__ == "__main__":
    unittest.main()
