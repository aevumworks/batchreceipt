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
            with self.assertRaises(ValueError):
                compare(a, b, "Report", ["navigation"], normalize_filter_defaults=True)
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

            names = ["merged-ranges", "validation", "print-scope", "navigation"]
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


    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in
                             ("openpyxl", "pandas", "xlsxwriter")),
                         "optional native spreadsheet dependencies")
    def test_native_autofilter_and_print_scope_same_snapshots(self):
        import openpyxl as ox
        import pandas as pd
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b, c, d, e = (root / name for name in
                            ("approved.xlsx", "other-writer.xlsx", "changed.xlsx",
                             "changed-print.xlsx", "unsupported.xlsx"))
            rows = [["ID", "Status"], ["A", "Ready"], ["B", "Hold"], ["C", "Ready"]]
            w = ox.Workbook(); s = w.active; s.title = "Report"
            for row in rows:
                s.append(row)
            s.auto_filter.ref = "A1:B4"; s.auto_filter.add_filter_column(1, ["Ready"])
            s.print_area = "A1:B4"; w.save(a); w.close()
            w = xlsxwriter.Workbook(b); s = w.add_worksheet("Report")
            for i, row in enumerate(rows):
                s.write_row(i, 0, row)
            s.autofilter("A1:B4"); s.filter_column_list("B", ["Ready"])
            s.print_area("A1:B4"); w.close()
            w = ox.load_workbook(a); s = w["Report"]
            s.auto_filter.filterColumn[0].filters.filter = ["Hold"]; w.save(c)
            s.print_area = "A1:B3"; w.save(d)
            from openpyxl.worksheet.filters import CustomFilter, CustomFilters
            col = s.auto_filter.filterColumn[0]
            col.filters = None
            col.customFilters = CustomFilters(customFilter=[CustomFilter(operator="equal", val="Hold")])
            w.save(e); w.close()
            original = {p: p.read_bytes() for p in (a, b, c, d, e)}
            frame = pd.read_excel(a)
            for path in (b, c, d, e):
                pd.testing.assert_frame_equal(frame, pd.read_excel(path))
            checks = ["autofilter", "print-scope"]
            for path, normalize, expected_code, states in (
                (a, False, 0, ("match", "match")),
                (b, False, 1, ("different", "different")),
                (b, True, 1, ("match", "different")),
                (c, True, 1, ("different", "match")),
                (d, True, 1, ("different", "different")),
                (e, True, 2, ("unavailable", "different")),
            ):
                argv = [sys.executable, "-S", "-B", "-m", "examples.xlsx_declaration_receipt",
                        str(a), str(path), "--sheet", "Report", "--check", "autofilter",
                        "--check", "print-scope"]
                if normalize:
                    argv.append("--normalize-filter-defaults")
                proc = subprocess.run(argv, capture_output=True)
                self.assertEqual(proc.returncode, expected_code, proc.stderr)
                result = json.loads(proc.stdout)
                self.assertEqual(tuple(result["checks"][k]["status"] for k in checks), states, result)
                self.assertEqual(result["approved_sha256"], hashlib.sha256(original[a]).hexdigest())
                self.assertEqual(result["delivered_sha256"], hashlib.sha256(original[path]).hexdigest())
                self.assertEqual(result["not_checked"], sorted(CHECKS.keys() - set(checks)))
                self.assertNotIn("Ready", proc.stdout.decode())
                self.assertNotIn("Hold", proc.stdout.decode())
                if normalize and path == b:
                    self.assertFalse(result["checks"]["autofilter"]["detail"]["literal_declarations_match"])
            # Filter normalization does not change the independent literal print policy.
            only_filter, code = compare(a, b, "Report", ["autofilter"], normalize_filter_defaults=True)
            self.assertEqual(code, 0)
            self.assertIn("print-scope", only_filter["not_checked"])
            from zipfile import ZipFile
            from xml.etree import ElementTree as ET
            from examples.xlsx_merge_receipt import S, tag
            names = []
            for path in (a, b):
                with ZipFile(path) as z:
                    book = ET.fromstring(z.read("xl/workbook.xml"))
                names.append(next(n.text for n in book.iter(tag(S, "definedName"))
                                  if n.get("name") == "_xlnm.Print_Area"))
            self.assertEqual(names, ["'Report'!$A$1:$B$4", "Report!$A$1:$B$4"])
            self.assertEqual(original, {p:p.read_bytes() for p in original})


class NamedReferenceCompositionTests(unittest.TestCase):
    def test_named_reference_scope_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"not_read.xlsx"
            for checks,name in ((["named-reference"],None),(["print-scope"],"ApprovedTotal"),
                                (["named-reference"],"=invalid"),(["named-reference"],"_xlnm.Print_Area")):
                with self.subTest(checks=checks,name=name), self.assertRaises(ValueError):
                    compare(path,path,"Report",checks,name=name)
            proc=subprocess.run([sys.executable,"-B","-m","examples.xlsx_declaration_receipt",str(path),str(path),
                                 "--sheet","Report","--check","named-reference","--name","First","--name","Second"],
                                capture_output=True)
            self.assertEqual(proc.returncode,2)
            self.assertIn(b"select exactly one",proc.stderr)

    @unittest.skipUnless(importlib.util.find_spec("xlsxwriter") and importlib.util.find_spec("openpyxl"),
                         "optional native XLSX dependencies")
    def test_native_named_binding_and_autofilter_independent_same_snapshot(self):
        import openpyxl
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            paths={}
            for case,choice,local in (("approved","Ready",None),("name_only","Ready","Data!$B$3"),
                                      ("filter_only","Hold",None),("both","Hold","Data!$B$3"),
                                      ("unsupported","Hold","OFFSET(Data!$B$2,1,0)")):
                path=root/(case+".xlsx")
                paths[case]=path
                with xlsxwriter.Workbook(path) as w:
                    report=w.add_worksheet("Report"); data=w.add_worksheet("Data")
                    for i,row in enumerate((("ID","State"),("A","Ready"),("B","Hold"))):
                        report.write_row(i,0,row)
                    report.autofilter("A1:B3"); report.filter_column_list("B",[choice])
                    report.print_area("A1:B3"); report.write_formula("D2","=ApprovedTotal",None,10)
                    data.write("B2",10); data.write("B3",20)
                    w.define_name("ApprovedTotal","=Data!$B$2")
                    if local is not None:
                        w.define_name("Report!ApprovedTotal","="+local)
            approved=paths["approved"]
            original={p:p.read_bytes() for p in paths.values()}
            for path in paths.values():
                b=openpyxl.load_workbook(path,data_only=True)
                self.assertEqual(b["Report"]["D2"].value,10)
                self.assertEqual(b["Data"]["B3"].value,20)
                b.close()
            checks=["named-reference","autofilter","print-scope"]
            for case,expected_code,states in (
                ("approved",0,("match","match","match")),
                ("name_only",1,("different","match","match")),
                ("filter_only",1,("match","different","match")),
                ("both",1,("different","different","match")),
                ("unsupported",2,("unavailable","different","match")),
            ):
                path=paths[case]
                argv=[sys.executable,"-S","-B","-m","examples.xlsx_declaration_receipt",
                      str(approved),str(path),"--sheet","Report","--name","ApprovedTotal"]
                for check in checks:
                    argv.extend(["--check",check])
                proc=subprocess.run(argv,capture_output=True)
                self.assertEqual(proc.returncode,expected_code,proc.stderr)
                result=json.loads(proc.stdout)
                self.assertEqual(tuple(result["checks"][c]["status"] for c in checks),states,result)
                self.assertEqual(result["approved_sha256"],hashlib.sha256(original[approved]).hexdigest())
                self.assertEqual(result["delivered_sha256"],hashlib.sha256(original[path]).hexdigest())
                self.assertIs(result["matches"],None if expected_code==2 else expected_code==0)
                if expected_code!=2:
                    binding=result["checks"]["named-reference"]["detail"]
                    self.assertEqual((binding["selected_sheet"],binding["selected_name"]),("Report","ApprovedTotal"))
            self.assertEqual(original,{p:p.read_bytes() for p in original})


class TableBindingCompositionTests(unittest.TestCase):
    def test_table_binding_scope_is_explicit(self):
        path=Path("not_read.xlsx")
        for checks,table in ((["table-binding"],None),(["navigation"],"Parts"),(["table-binding"],"=invalid")):
            with self.assertRaises(ValueError):compare(path,path,"Report",checks,table=table)
        for checks,table,pin in ((["table-binding"],"Parts","bad"),(["navigation"],None,False)):
            with self.assertRaises(ValueError):compare(path,path,"Report",checks,table=table,approved_sha256=pin)

    @unittest.skipUnless(importlib.util.find_spec("xlsxwriter") and importlib.util.find_spec("openpyxl"),
                         "optional native XLSX dependencies")
    def test_native_table_binding_independent_same_snapshot(self):
        import openpyxl
        import xlsxwriter
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);paths={}
            cases=(("approved","A1:B4","Ready","Data!$B$2"),
                   ("table_only","A1:B3","Ready","Data!$B$2"),
                   ("name_only","A1:B4","Ready","Data!$B$3"),
                   ("filter_only","A1:B4","Hold","Data!$B$2"),
                   ("all_three","A1:B3","Hold","Data!$B$3"))
            for case,ref,choice,name in cases:
                path=root/(case+".xlsx");paths[case]=path
                with xlsxwriter.Workbook(path) as w:
                    report=w.add_worksheet("Report");data=w.add_worksheet("Data")
                    for i,row in enumerate((("Code","Amount"),("P1",10),("P2",20),("P3",30))):
                        report.write_row(i,0,row)
                    report.add_table(ref,{"name":"Parts","columns":[{"header":"Code"},{"header":"Amount"}]})
                    for i,row in enumerate((("Item","State"),("A","Ready"),("B","Hold"))):
                        report.write_row(i,3,row)
                    report.autofilter("D1:E3");report.filter_column_list("E",[choice])
                    report.write_formula("G2","=SUM(Parts[Amount])",None,60)
                    report.write_formula("H2","=ApprovedTotal",None,10)
                    report.print_area("A1:H4")
                    data.write("B2",10);data.write("B3",20)
                    w.define_name("ApprovedTotal","="+name)
            approved=paths["approved"]
            bad=root/"unsupported.xlsx";paths["unsupported"]=bad
            with ZipFile(paths["all_three"]) as src,ZipFile(bad,"w") as dst:
                for n in src.namelist():
                    data=src.read(n)
                    if n=="xl/worksheets/_rels/sheet1.xml.rels":
                        data=data.replace(b"../tables/table1.xml",b"https://example.invalid/table.xml")
                    dst.writestr(n,data)
            original={path:path.read_bytes() for path in paths.values()}
            pin=hashlib.sha256(original[approved]).hexdigest()
            for key,path in paths.items():
                if key=="unsupported":continue # malformed relationship not passed to native reader
                wb=openpyxl.load_workbook(path,data_only=True)
                self.assertEqual(wb["Report"]["G2"].value,60)
                self.assertEqual(wb["Report"]["H2"].value,10)
                self.assertEqual(wb["Report"]["B4"].value,30)
                wb.close()
            checks=["table-binding","named-reference","autofilter","print-scope"]
            for case,expected_code,states in (
                ("approved",0,("match","match","match","match")),
                ("table_only",1,("different","match","match","match")),
                ("name_only",1,("match","different","match","match")),
                ("filter_only",1,("match","match","different","match")),
                ("all_three",1,("different","different","different","match")),
                ("unsupported",2,("unavailable","different","different","match"))):
                path=paths[case]
                argv=[sys.executable,"-S","-B","-m","examples.xlsx_declaration_receipt",str(approved),str(path),
                      "--sheet","Report","--table","Parts","--name","ApprovedTotal","--require-approved-sha256",pin]
                for check in checks:argv.extend(["--check",check])
                proc=subprocess.run(argv,capture_output=True,timeout=20)
                self.assertEqual(proc.returncode,expected_code,proc.stderr)
                result=json.loads(proc.stdout)
                self.assertEqual(tuple(result["checks"][c]["status"] for c in checks),states,result)
                self.assertEqual(result["approved_sha256"],pin)
                self.assertEqual(result["delivered_sha256"],hashlib.sha256(original[path]).hexdigest())
                self.assertEqual(result["not_checked"],sorted(CHECKS.keys()-set(checks)))
                self.assertNotIn("Amount",proc.stdout.decode())
                self.assertNotIn("Ready",proc.stdout.decode())
            argv[argv.index("--require-approved-sha256")+1]="0"*64
            bad_pin=subprocess.run(argv,capture_output=True,timeout=20)
            self.assertEqual(bad_pin.returncode,2);self.assertEqual(bad_pin.stdout,b"")
            self.assertEqual(original,{path:path.read_bytes() for path in original})


if __name__ == "__main__":
    unittest.main()
