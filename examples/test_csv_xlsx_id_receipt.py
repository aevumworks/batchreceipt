import csv
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from csv_xlsx_id_receipt import compare, read_xlsx
from id_receipt import load


@unittest.skipUnless(importlib.util.find_spec("openpyxl"), "optional openpyxl")
class CSVXLSXIDTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.csv = self.root / "original.csv"
        self.xlsx = self.root / "received.xlsx"
        self.ids = ["000123", "999999999999999", "9007199254740992", "9007199254740993", "12345678901234567"]
        with self.csv.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Key", "ID"])
            w.writerows((str(i), x) for i, x in enumerate(self.ids))

    def write_book(self, rows, style=False):
        from openpyxl import Workbook
        w = Workbook()
        w.active.append(["ID", "Key"])
        for value, key in rows:
            w.active.append([value, key])
            if style:
                w.active.cell(w.active.max_row, 1).number_format = "@"
        w.save(self.xlsx)

    def check(self):
        return compare(load(self.csv, "Key", "ID"), read_xlsx(self.xlsx, "Sheet", "Key", "ID"))

    def test_real_numeric_cells_not_saved_by_text_number_style(self):
        for style in (False, True):
            with self.subTest(style=style):
                self.write_book([(int(x), str(i)) for i, x in enumerate(self.ids)], style=style)
                result = self.check()
                self.assertEqual(result["review_rows"], 5)
                self.assertTrue(all(row["status"] == "not_literal_text" for row in result["differences"]))
        self.write_book(list(reversed([(x, str(i)) for i, x in enumerate(self.ids)])))
        self.assertEqual(self.check()["review_rows"], 0)

    def test_missing_extra_changed_formula_and_duplicate_keys(self):
        self.write_book([(self.ids[1], "0"), (self.ids[0], "1"), ("=1+2", "2"), (self.ids[3], "3"), ("new", "new")])
        self.assertEqual([r["status"] for r in self.check()["differences"]],
                         ["changed_text", "changed_text", "not_literal_text", "missing_row", "extra_row"])
        for rows in ([("a", "0"), ("b", "0")], [("a", 0)]):
            self.write_book(rows)
            with self.assertRaises(ValueError):
                self.check()

    def test_cli_never_emits_raw_values_and_preserves_inputs(self):
        self.write_book([(int(x), str(i)) for i, x in enumerate(self.ids)])
        before = [p.read_bytes() for p in (self.csv, self.xlsx)]
        c = [sys.executable, str(Path(__file__).with_name("csv_xlsx_id_receipt.py")), str(self.csv), str(self.xlsx), "--sheet", "Sheet", "--key", "Key", "--id", "ID"]
        r = subprocess.run(c, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(json.loads(r.stdout)["review_rows"], 5)
        self.assertNotIn(self.ids[3], r.stdout)
        self.assertEqual(before, [p.read_bytes() for p in (self.csv, self.xlsx)])
        self.xlsx.write_bytes(b"not a workbook")
        self.assertEqual(subprocess.run(c, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
