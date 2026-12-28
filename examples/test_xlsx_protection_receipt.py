import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.xlsx_protection_receipt import compare
from examples.xlsx_declaration_receipt import compare as combined

ROOT=Path(__file__).resolve().parents[1]


class EditPolicyTests(unittest.TestCase):
    def test_native_same_values_different_edit_policy(self):
        try:
            import xlsxwriter
            import openpyxl
            import pandas as pd
        except ImportError:
            self.skipTest("requires native workbook writers")
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            def make(label,*,sheet=True,unlocked=True,hidden=True,select_locked=False,crop=False):
                path=root/f"{label}.xlsx"
                with xlsxwriter.Workbook(path) as book:
                    page=book.add_worksheet("Report")
                    input_style=book.add_format({"locked":not unlocked})
                    formula_style=book.add_format({"locked":True,"hidden":hidden})
                    page.write_row(0,0,["Input","Total"])
                    page.write_number(1,0,20,input_style)
                    page.write_formula(1,1,"=A2*2",formula_style,40)
                    if sheet:page.protect("",{"select_locked_cells":select_locked})
                    page.print_area("A1:A2" if crop else "A1:B2")
                return path
            approved=make("approved")
            variants=[("same",make("same"),0,True,[]),
                      ("unprotected",make("unprotected",sheet=False),1,False,[]),
                      ("locked_input",make("locked_input",unlocked=False),1,True,["A2"]),
                      ("visible_formula",make("visible_formula",hidden=False),1,True,["B2"]),
                      ("selection_policy",make("selection_policy",select_locked=True),1,False,[])]
            baseline=pd.read_excel(approved,sheet_name="Report")
            self.assertEqual(baseline.to_dict("records"),[{"Input":20,"Total":40}])
            digest=hashlib.sha256(approved.read_bytes()).hexdigest()
            observed=[]
            for label,candidate,exitcode,sheet_match,changed in variants:
                self.assertTrue(baseline.equals(pd.read_excel(candidate,sheet_name="Report")))
                book=openpyxl.load_workbook(candidate,data_only=False);page=book["Report"]
                native={"sheet_protected":page.protection.sheet,"input_locked":page["A2"].protection.locked,
                        "formula_hidden":page["B2"].protection.hidden,"formula":page["B2"].value,
                        "select_locked_cells":page.protection.selectLockedCells}
                book.close()
                self.assertEqual(native["formula"],"=A2*2")
                self.assertEqual(native["sheet_protected"],label!="unprotected")
                self.assertEqual(native["input_locked"],label=="locked_input")
                self.assertEqual(native["formula_hidden"],label!="visible_formula")
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_protection_receipt",
                                  str(approved),str(candidate),"--sheet","Report","--cell","A2","--cell","B2",
                                  "--require-approved-sha256",digest],cwd=ROOT,capture_output=True,timeout=30)
                self.assertEqual(r.returncode,exitcode,r.stderr)
                receipt=json.loads(r.stdout)
                self.assertEqual(receipt["sheet_policy_matches"],sheet_match)
                self.assertEqual([x["cell"] for x in receipt["changed_cells"]],changed)
                self.assertFalse(receipt["security_or_enforcement_verified"])
                observed.append({"case":label,"exit":exitcode,"native":native})
            self.assertNotEqual(observed[0]["native"]["select_locked_cells"],observed[-1]["native"]["select_locked_cells"])
            both=make("both",unlocked=False,crop=True)
            result,code=combined(approved,both,"Report",["edit-policy","print-scope"],
                                 approved_sha256=digest,policy_cells=["A2","B2"])
            self.assertEqual(code,1)
            self.assertEqual({k:v["status"] for k,v in result["checks"].items()},
                             {"edit-policy":"different","print-scope":"different"})
            from zipfile import ZipFile
            marked=root/"unsupported-marked.xlsx"
            with ZipFile(both) as source,ZipFile(marked,"w") as dest:
                for info in source.infolist():
                    data=source.read(info)
                    if info.filename=="xl/worksheets/sheet1.xml":
                        # Fictional unsupported credential attribute, never a real password.
                        data=data.replace(b"<sheetProtection ",b'<sheetProtection password="ABCD" ',1)
                    dest.writestr(info,data)
            result,code=combined(approved,marked,"Report",["edit-policy","print-scope"],
                                 approved_sha256=digest,policy_cells=["A2","B2"])
            self.assertEqual(code,2)
            self.assertEqual(result["checks"]["edit-policy"]["status"],"unavailable")
            self.assertEqual(result["checks"]["print-scope"]["status"],"different")
            self.assertNotIn("ABCD",json.dumps(result))
            with self.assertRaises(ValueError):compare(approved,approved,"Report",["A2"],"0"*64)
            with self.assertRaises(ValueError):combined(approved,approved,"Report",["edit-policy"],policy_cells=["A2"])
            with self.assertRaises(ValueError):combined(approved,approved,"Report",["print-scope"],policy_cells=["A2"])
            self.assertEqual(hashlib.sha256(approved.read_bytes()).hexdigest(),digest)
            print(json.dumps({"native_edit_policy":observed},sort_keys=True))
