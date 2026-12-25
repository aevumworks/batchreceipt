import csv
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

try:
    import openpyxl
except ImportError:
    openpyxl = None
try:
    import pandas
    import xlsxwriter
except ImportError:
    pandas = xlsxwriter = None

from xlsx_error_receipt import inspect, bounds

CLI = Path(__file__).with_name("xlsx_error_receipt.py")
ERRORS = ["#NULL!", "#DIV/0!", "#VALUE!", "#REF!", "#NAME?", "#NUM!", "#N/A"]


@unittest.skipUnless(openpyxl, "requires openpyxl")
class ErrorReceiptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "report.xlsx"

    def run_cli(self, sheet="Report", area="B2:B20"):
        return subprocess.run([sys.executable, str(CLI), str(self.path),
                               "--sheet", sheet, "--range", area],
                              capture_output=True, text=True)

    def test_typed_error_and_literal_and_blank(self):
        w = openpyxl.Workbook()
        sheet = w.active
        sheet.title = "Report"
        sheet["B2"] = "#REF!"
        sheet["B3"] = "#REF!"
        sheet["B3"].data_type = "s"
        sheet["C2"] = "#DIV/0!"
        w.save(self.path)
        before = hashlib.sha256(self.path.read_bytes()).digest()
        self.assertEqual(inspect(self.path, "Report", "B2:B20")["error_cells"], ["B2"])
        self.assertEqual(self.run_cli().returncode, 1)
        self.assertEqual(self.run_cli(area="B3:B20").returncode, 0)
        self.assertEqual(self.run_cli(area="XFD99999").returncode, 0)
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).digest(), before)

    def test_bounds_and_unavailable(self):
        w = openpyxl.Workbook()
        w.active.title = "Report"
        w.save(self.path)
        for area in ("A:A", "B2:A1", "XFE1", "A100001", "A1:B10001", "A0"):
            with self.subTest(area=area):
                with self.assertRaises(ValueError):
                    bounds(area)
        self.assertEqual(self.run_cli(sheet="Missing").returncode, 2)
        self.assertEqual(self.run_cli(area="A1:B10001").returncode, 2)
        self.path.write_bytes(b"not XLSX")
        self.assertEqual(self.run_cli().returncode, 2)

    @unittest.skipUnless(pandas is not None and xlsxwriter is not None,
                         "requires pandas and XlsxWriter")
    def test_actual_dataframe_export_collapses_errors(self):
        w = xlsxwriter.Workbook(self.path)
        s = w.add_worksheet("Report")
        s.write_row(0, 0, ["row", "value"])
        for i, error in enumerate(ERRORS):
            r = i * 2 + 1
            s.write_string(r, 0, f"error-{i}")
            s.write_formula(r, 1, "=1/0", None, error)
            s.write_string(r + 1, 0, f"text-{i}")
            s.write_string(r + 1, 1, error)
        s.write_string(15, 0, "blank")
        s.write_row(16, 0, ["ok", "ready"])
        w.close()
        expected = [f"B{i}" for i in range(2, 16, 2)]
        self.assertEqual(inspect(self.path, "Report", "B2:B17")["error_cells"], expected)
        for config in ({}, {"dtype": str, "keep_default_na": False},
                       {"dtype": str, "na_filter": False}):
            with self.subTest(config=config):
                df = pandas.read_excel(self.path, sheet_name="Report", **config)
                records = {r["row"]: r["value"] for r in csv.DictReader(io.StringIO(df.to_csv(index=False)))}
                self.assertEqual(len(records), 16)
                self.assertEqual([records[f"error-{i}"] for i in range(7)], [""] * 7)
                self.assertEqual(records["blank"], "")
                if config:
                    self.assertEqual([records[f"text-{i}"] for i in range(7)], ERRORS)


if __name__ == "__main__":
    unittest.main()
