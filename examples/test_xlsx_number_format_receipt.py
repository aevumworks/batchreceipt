"""Native style-only replay: XLSX data remains equal, format declarations differ."""
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile,ZIP_DEFLATED

from examples.xlsx_number_format_receipt import compare


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("openpyxl","xlsxwriter","pandas")),
                     "optional native spreadsheet dependencies")
class NumberFormatReceiptTests(unittest.TestCase):
    def test_native_same_worksheet_different_number_formats(self):
        import openpyxl
        import pandas as pd
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            original=root/"original.xlsx"
            with xlsxwriter.Workbook(original) as book:
                page=book.add_worksheet("Report")
                page.write_row("A1",["metric","value"])
                formats=["0.000%","#,##0.00,","0.0000"]
                for i,(name,value,code) in enumerate(zip(("rate","amount","count"),(0.125,123456,17),formats),1):
                    page.write(i,0,name);page.write_number(i,1,value,book.add_format({"num_format":code}))
            with ZipFile(original) as archive:
                members={n:archive.read(n) for n in archive.namelist()}
            styles=members["xl/styles.xml"]
            pin=hashlib.sha256(original.read_bytes()).hexdigest()
            original_frame=pd.read_excel(original)
            options=[("same",styles,formats,[]),
                ("percent_removed",styles.replace(b'formatCode="0.000%"',b'formatCode="0.000"'),["0.000",formats[1],formats[2]],["B2"]),
                ("scaling_removed",styles.replace(b'formatCode="#,##0.00,"',b'formatCode="#,##0.00"'),[formats[0],"#,##0.00",formats[2]],["B3"]),
                ("hidden_values",styles.replace(b'formatCode="0.0000"',b'formatCode=";;;"'),[formats[0],formats[1],";;;"],["B4"]),
                ("renumber_custom",styles.replace(b'numFmtId="164"',b'numFmtId="264"').replace(b'numFmtId="165"',b'numFmtId="265"').replace(b'numFmtId="166"',b'numFmtId="266"'),formats,[])]
            for name,replacement,wanted,changed in options:
                with self.subTest(name=name):
                    if name!="same":self.assertNotEqual(replacement,styles)
                    target=root/(name+".xlsx")
                    with ZipFile(target,"w",ZIP_DEFLATED) as archive:
                        for n,data in members.items():archive.writestr(n,replacement if n=="xl/styles.xml" else data)
                    with ZipFile(target) as archive:
                        self.assertIsNone(archive.testzip())
                        self.assertEqual(set(archive.namelist()),set(members))
                        for n,data in members.items():
                            if n!="xl/styles.xml":self.assertEqual(archive.read(n),data)
                    pd.testing.assert_frame_equal(original_frame,pd.read_excel(target))
                    wb=openpyxl.load_workbook(target,read_only=True,data_only=False)
                    try:self.assertEqual([wb["Report"][f"B{i}"].number_format for i in (2,3,4)],wanted)
                    finally:wb.close()
                    before=hashlib.sha256(target.read_bytes()).hexdigest()
                    r=compare(original,target,"Report",["B2","B3","B4"],pin)
                    self.assertEqual(r["matches"],not changed)
                    self.assertEqual([x["cell"] for x in r["changed"]],changed)
                    self.assertEqual(hashlib.sha256(target.read_bytes()).hexdigest(),before)
            self.assertEqual(hashlib.sha256(original.read_bytes()).hexdigest(),pin)
            with self.assertRaises(ValueError):compare(original,original,"Report",["B2"],"0"*64)
            with self.assertRaises(ValueError):compare(original,original,"Report",["B2","B2"],pin)
            with self.assertRaises(ValueError):compare(original,original,"Report",["A2"],pin)

    def test_number_format_and_print_scope_independent(self):
        import openpyxl
        import pandas as pd
        import xlsxwriter
        from examples.xlsx_declaration_receipt import compare as composed
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            original=root/"original.xlsx"
            with xlsxwriter.Workbook(original) as book:
                s=book.add_worksheet("Report")
                s.write_row("A1",["metric","value"])
                s.write("A2","share");s.write_number("B2",0.125,book.add_format({"num_format":"0.000%"}))
                s.write("A3","amount");s.write_number("B3",1000)
                s.print_area("A1:B3")
            with ZipFile(original) as arc:
                parts={n:arc.read(n) for n in arc.namelist()}
            style=parts["xl/styles.xml"]
            workbook=parts["xl/workbook.xml"]
            altered_style=style.replace(b'formatCode="0.000%"',b'formatCode="0.000"')
            altered_print=workbook.replace(b"$A$1:$B$3",b"$A$1:$B$2")
            self.assertNotEqual(style,altered_style)
            self.assertNotEqual(workbook,altered_print)
            pin=hashlib.sha256(original.read_bytes()).hexdigest()
            checks=["number-format","print-scope"]
            rows=[
                ("control",style,workbook,["B2"],"match","match",0),
                ("format",altered_style,workbook,["B2"],"different","match",1),
                ("print",style,altered_print,["B2"],"match","different",1),
                ("both",altered_style,altered_print,["B2"],"different","different",1),
                ("unavailable",style,altered_print,["A2"],"unavailable","different",2),
            ]
            frame=pd.read_excel(original)
            for name,stype,wtype,cells,fmt_status,print_status,code in rows:
                candidate=root/(name+".xlsx")
                with ZipFile(candidate,"w",ZIP_DEFLATED) as arc:
                    for n,data in parts.items():
                        arc.writestr(n,stype if n=="xl/styles.xml" else wtype if n=="xl/workbook.xml" else data)
                pd.testing.assert_frame_equal(frame,pd.read_excel(candidate))
                result,actual=composed(original,candidate,"Report",checks,approved_sha256=pin,format_cells=cells)
                self.assertEqual(actual,code,(name,result))
                self.assertEqual(result["checks"]["number-format"]["status"],fmt_status)
                self.assertEqual(result["checks"]["print-scope"]["status"],print_status)
            with self.assertRaises(ValueError):
                composed(original,original,"Report",checks,format_cells=["B2"])
            with self.assertRaises(ValueError):
                composed(original,original,"Report",["print-scope"],approved_sha256=pin,format_cells=["B2"])
