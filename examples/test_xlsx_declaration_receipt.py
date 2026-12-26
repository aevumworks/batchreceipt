import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_declaration_receipt import CHECKS, compare, snapshot


class DeclarationReceiptTests(unittest.TestCase):
    def test_selection_and_snapshot_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.xlsx"; b = root / "b.xlsx"
            a.write_bytes(b"fixture")
            self.assertEqual(snapshot(a, b), hashlib.sha256(b"fixture").hexdigest())
            self.assertEqual(a.read_bytes(), b.read_bytes())
            for checks in ([], ["unknown"], ["validation", "validation"]):
                with self.assertRaises(ValueError):
                    compare(a, b, "Report", checks)
            oversized = root / "large"
            with oversized.open("wb") as stream:
                stream.truncate(8*1024*1024 + 1)
            with self.assertRaises(ValueError):
                snapshot(oversized, root / "out")
            self.assertFalse((root / "out").exists())

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_independent_declaration_delivery(self):
        import openpyxl as ox
        from openpyxl.worksheet.datavalidation import DataValidation
        import pandas as pd
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, equivalent, changed, dropped = (root / name for name in
                                               ("approved.xlsx", "saved.xlsx", "cropped.xlsx", "export.xlsx"))
            w = ox.Workbook(); s = w.active; s.title = "Report"
            for row in (("ID", "Amount"), ("R01", 10), ("R02", 20), ("R03", 30)):
                s.append(row)
            s.merge_cells("D2:E2")
            dv = DataValidation(type="whole", operator="between", formula1="1", formula2="100")
            s.add_data_validation(dv); dv.add("B2:B4")
            s.print_area = "A1:B4"; s.print_title_rows = "1:1"
            w.save(a); w.close()
            w = ox.load_workbook(a); w.save(equivalent)
            w["Report"].print_area = "A1:B3"; w.save(changed); w.close()
            frame = pd.read_excel(a, sheet_name="Report")
            frame.to_excel(dropped, sheet_name="Report", index=False, engine="openpyxl")
            files = (a, equivalent, changed, dropped)
            original = {f: f.read_bytes() for f in files}
            for f in files:
                pd.testing.assert_frame_equal(frame, pd.read_excel(f, sheet_name="Report"))

            def run(left, right, checks, expected_code, expected_status):
                args = [sys.executable, "-m", "examples.xlsx_declaration_receipt",
                        str(left), str(right), "--sheet", "Report"]
                for check in checks:
                    args += ["--check", check]
                proc = subprocess.run(args, capture_output=True)
                self.assertEqual(proc.returncode, expected_code, proc.stderr)
                result = json.loads(proc.stdout)
                self.assertEqual({k: v["status"] for k, v in result["checks"].items()}, expected_status)
                self.assertEqual(result["not_checked"], sorted(CHECKS.keys() - set(checks)))
                self.assertEqual(result["approved_sha256"], hashlib.sha256(original[left]).hexdigest())
                self.assertEqual(result["delivered_sha256"], hashlib.sha256(original[right]).hexdigest())
                self.assertIs(result["matches"], None if expected_code == 2 else expected_code == 0)

            names = list(CHECKS)
            run(a, equivalent, names, 0, dict.fromkeys(names, "match"))
            run(a, changed, names, 1, {"merged-ranges": "match", "validation": "match", "print-scope": "different", "navigation": "match"})
            run(a, dropped, names, 1, {**dict.fromkeys(["merged-ranges", "validation", "print-scope"], "different"), "navigation": "match"})
            run(a, changed, ["merged-ranges"], 0, {"merged-ranges": "match"})
            run(dropped, a, names, 2, {"merged-ranges": "different", "validation": "unavailable", "print-scope": "unavailable", "navigation": "match"})
            self.assertEqual(original, {f: f.read_bytes() for f in files})

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_navigation_and_selected_sheet_are_independent(self):
        import openpyxl as ox
        import pandas as pd
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a,b,c,d = (root/name for name in ("approved.xlsx","hidden.xlsx","hidden-cropped.xlsx","ambiguous.xlsx"))
            w=ox.Workbook(); s=w.active; s.title="Report"
            s.append(["ID","Amount"]); s.append(["A01",10]); s.append(["A02",20])
            s.print_area="A1:B3"; w.create_sheet("Archive").append(["Archive"])
            w.save(a); w.close()
            w=ox.load_workbook(a); w["Archive"].sheet_state="veryHidden"; w.save(b)
            w["Report"].print_area="A1:B2"; w.save(c); w.close()
            with ZipFile(c) as src, ZipFile(d,"w") as dst:
                for name in src.namelist():
                    raw=src.read(name)
                    if name=="xl/workbook.xml":
                        raw=raw.replace(b"</bookViews>",b"<workbookView/></bookViews>")
                    dst.writestr(name,raw)
            original=pd.read_excel(a,sheet_name="Report")
            for path in (b,c,d):
                pd.testing.assert_frame_equal(original,pd.read_excel(path,sheet_name="Report"))
            for path,code,status in ((b,1,("match","different")),(c,1,("different","different")),
                                     (d,2,("different","unavailable"))):
                report, actual=compare(a,path,"Report",["print-scope","navigation"])
                self.assertEqual(actual,code)
                self.assertEqual(tuple(report["checks"][k]["status"] for k in ("print-scope","navigation")),status)
            proc=subprocess.run([sys.executable,"-m","examples.xlsx_declaration_receipt",str(a),str(b),
                                 "--check","navigation"],capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["checks"]["navigation"]["detail"]["different"],["visibility"])
            with self.assertRaises(ValueError):
                compare(a,b,None,["navigation","print-scope"])


if __name__ == "__main__":
    unittest.main()
