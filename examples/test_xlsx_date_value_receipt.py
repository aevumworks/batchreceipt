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


if __name__ == "__main__":
    unittest.main()
