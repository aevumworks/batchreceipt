import hashlib
import importlib.util
import unittest
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import zipfile
import xml.etree.ElementTree as ET

from xlsx_date_value_receipt import expected_cells, date_status, inspect


class DateReceiptTests(unittest.TestCase):
    def test_expected_and_unsupported_values(self):
        expected=expected_cells(["B2=2026-02-01"])["B2"]
        self.assertEqual(date_status(datetime(2026,2,1),expected),"matched")
        self.assertEqual(date_status(date(2030,2,2),expected),"mismatch")
        for value in (None, "2026-02-01", 46054, datetime(2026,2,1,12), date(1900,2,28)):
            self.assertEqual(date_status(value,expected),"unsupported")
        for bad in ([],["a1=2026-02-01"],["B2=20260201"],["XFE1=2026-02-01"],
                    ["B2=1900-02-28"],["B2=2026-02-01","B2=2026-02-02"]):
            with self.assertRaises(ValueError):
                expected_cells(bad)


@unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("openpyxl","xlsxwriter")),
                     "optional spreadsheet libraries unavailable")
class ActualDateSystemTests(unittest.TestCase):
    def test_raw_serial_and_decoded_date_are_different_contracts(self):
        import xlsxwriter
        ns={"m":"http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        with TemporaryDirectory() as d:
            paths=[]
            serial=None
            serials=[]
            for name,epoch,copy in (("old",False,False),("new",True,False),("wrong",True,True)):
                path=Path(d)/f"{name}.xlsx"
                wb=xlsxwriter.Workbook(path,{"date_1904":epoch})
                sheet=wb.add_worksheet("Archive")
                fmt=wb.add_format({"num_format":"yyyy-mm-dd"})
                if copy: sheet.write_number("B2",int(serial),fmt)
                else: sheet.write_datetime("B2",datetime(2026,2,1),fmt)
                sheet.write_formula("B3","=DATE(2026,2,1)",fmt,46054)
                wb.close()
                with zipfile.ZipFile(path) as archive:
                    raw=ET.fromstring(archive.read("xl/worksheets/sheet1.xml")).find(".//m:c[@r='B2']/m:v",ns).text
                if name=="old":serial=raw
                serials.append(int(raw))
                before=hashlib.sha256(path.read_bytes()).digest()
                report=inspect(path,"Archive",expected_cells(["B2=2026-02-01"]))
                self.assertEqual(report["matched"],not copy)
                self.assertEqual(inspect(path,"Archive",expected_cells(["B3=2026-02-01"]))["cells"]["B3"],"unsupported")
                self.assertEqual(hashlib.sha256(path.read_bytes()).digest(),before)
            self.assertEqual(serials[0],serials[2])
            self.assertEqual(serials[0]-serials[1],1462)


    def test_workbook_flag_only_changes_date_not_plain_integer(self):
        import openpyxl
        import xlsxwriter
        with TemporaryDirectory() as d:
            root=Path(d); baseline=root/"baseline.xlsx"; flag=root/"flag.xlsx"; corrected=root/"corrected.xlsx"
            wb=xlsxwriter.Workbook(baseline)
            sheet=wb.add_worksheet("Archive"); fmt=wb.add_format({"num_format":"yyyy-mm-dd"})
            sheet.write_datetime("B2",datetime(2011,7,5),fmt)
            sheet.write_number("C2",40729);wb.close()
            def members(path):
                with zipfile.ZipFile(path) as z:
                    self.assertIsNone(z.testzip())
                    return {n:z.read(n) for n in z.namelist()}
            original=members(baseline)
            book="xl/workbook.xml";sheet_path="xl/worksheets/sheet1.xml"
            key=b'<workbookPr defaultThemeVersion='
            self.assertEqual(original[book].count(key),1)
            altered=original[book].replace(key,b'<workbookPr date1904="1" defaultThemeVersion=')
            old_cell=b'<c r="B2" s="1"><v>40729</v></c>'
            self.assertEqual(original[sheet_path].count(old_cell),1)
            changed_cell=old_cell.replace(b'40729',b'39267')
            for path, repair in ((flag,False),(corrected,True)):
                with zipfile.ZipFile(baseline) as src, zipfile.ZipFile(path,"w") as dst:
                    for info in src.infolist():
                        data=src.read(info)
                        if info.filename==book: data=altered
                        if repair and info.filename==sheet_path: data=data.replace(old_cell,changed_cell)
                        dst.writestr(info,data)
                observed=members(path)
                self.assertEqual(set(observed),set(original))
                self.assertEqual({n for n in observed if observed[n]!=original[n]},
                                 {book,sheet_path} if repair else {book})
                self.assertEqual(observed["xl/styles.xml"],original["xl/styles.xml"])
            expected=expected_cells(["B2=2011-07-05"])
            snapshot={p:p.read_bytes() for p in (baseline,flag,corrected)}
            for path, wanted_decoded, status, epoch in (
                (baseline,datetime(2011,7,5),"matched","1900"),
                (flag,datetime(2015,7,6),"mismatch","1904"),
                (corrected,datetime(2011,7,5),"matched","1904"),
            ):
                w=openpyxl.load_workbook(path,read_only=True,data_only=False,keep_links=False)
                try:
                    self.assertEqual(w["Archive"]["B2"].value,wanted_decoded)
                    self.assertIs(type(w["Archive"]["C2"].value),int)
                    self.assertEqual(w["Archive"]["C2"].value,40729)
                finally: w.close()
                self.assertEqual(inspect(path,"Archive",expected),
                                 {"matched":status=="matched","date_system":epoch,"cells":{"B2":status}})
            self.assertEqual(snapshot,{p:p.read_bytes() for p in snapshot})


if __name__ == "__main__":
    unittest.main()
