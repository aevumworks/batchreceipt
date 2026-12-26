import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from examples.xlsx_validation_receipt import compare,read,reference_bounds


class ValidationReceiptTests(unittest.TestCase):
    def test_coordinate_bounds(self):
        for ref in ("A1","XFD1048576","B2:B20"): reference_bounds(ref)
        for ref in ("A0","XFE1","A1048577","A3:A2","A1:B2:C3","$A$1","A1 B1"):
            with self.assertRaises(ValueError): reference_bounds(ref)

    @unittest.skipUnless(importlib.util.find_spec("openpyxl") and importlib.util.find_spec("pandas"),
                         "optional native spreadsheet dependencies")
    def test_native_pandas_export_preserves_values_but_drops_validation(self):
        import openpyxl
        from openpyxl.worksheet.datavalidation import DataValidation
        import pandas as pd
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);a=root/"approved.xlsx";b=root/"export.xlsx";c=root/"changed.xlsx"
            for path,formula,end in ((a,'"Open,Closed"',10),(c,'"Open,Pending"',9)):
                book=openpyxl.Workbook();sheet=book.active;sheet.title="Report"
                for row in (("Status","Count"),("Open",1),("Closed",2)):sheet.append(row)
                dv=DataValidation(type="list",formula1=formula,showErrorMessage=True)
                sheet.add_data_validation(dv);dv.add(f"A2:A{end}")
                dv2=DataValidation(type="whole",operator="between",formula1="1",formula2="5")
                sheet.add_data_validation(dv2);dv2.add("B2:B10")
                book.save(path);book.close()
            original=pd.read_excel(a,sheet_name="Report")
            original.to_excel(b,sheet_name="Report",index=False)
            for p in (b,c):pd.testing.assert_frame_equal(original,pd.read_excel(p,sheet_name="Report"))
            snap={p:p.read_bytes() for p in (a,b,c)}
            self.assertTrue(compare(a,a,"Report")["matches"])
            lost=compare(a,b,"Report")
            self.assertEqual((lost["reference_count"],lost["delivery_count"],len(lost["missing_rules"])),(2,0,2))
            changed=compare(a,c,"Report")
            self.assertEqual((len(changed["missing_rules"]),len(changed["added_rules"])),(1,1))
            self.assertNotIn("Pending",json.dumps(changed))
            proc=subprocess.run([sys.executable,"-m","examples.xlsx_validation_receipt",str(a),str(b),
                                 "--sheet","Report"],capture_output=True)
            self.assertEqual(proc.returncode,1,proc.stderr)
            self.assertEqual(json.loads(proc.stdout),lost)
            self.assertEqual(snap,{p:p.read_bytes() for p in (a,b,c)})
            bad=root/"bad.xlsx"
            with ZipFile(a) as src,ZipFile(bad,"w") as dst:
                for name in src.namelist():
                    raw=src.read(name)
                    if name=="xl/worksheets/sheet1.xml":
                        raw=raw.replace(b'<dataValidations count="2">',b'<dataValidations count="3">')
                    dst.writestr(name,raw)
            with self.assertRaises(ValueError):read(bad,"Report")
            reordered=root/"reordered.xlsx"
            book=openpyxl.load_workbook(a)
            book["Report"].data_validations.dataValidation.reverse()
            book.save(reordered);book.close()
            order=compare(a,reordered,"Report")
            self.assertFalse(order["matches"])
            self.assertFalse(order["rule_order_matches"])
            self.assertEqual((order["missing_rules"],order["added_rules"]),([],[]))


if __name__=="__main__":unittest.main()
