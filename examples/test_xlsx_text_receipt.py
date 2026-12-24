import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from xlsx_text_receipt import compare, read_markdown, read_xlsx


@unittest.skipUnless(importlib.util.find_spec("openpyxl"), "optional openpyxl")
class XLSXTextReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.xlsx = self.root / "source.xlsx"
        self.md = self.root / "table.md"
        self.columns = ["ID", "Region"]
        self.write_book([
            ["a", "0001.20", "NA", 7.5],
            [None, None, None, None],
            ["b", "0002.30", "N/A", 12],
            ["c", "9007199254740993", "JP", 2.25],
        ])

    def write_book(self, rows):
        from openpyxl import Workbook
        w = Workbook()
        s = w.active
        s.append(["Row", "ID", "Region", "Amount"])
        for row in rows:
            s.append(row)
        w.save(self.xlsx)

    def write_table(self, rows):
        self.md.write_text("| Region | Row | ID |\n| :--- | --- | ---: |\n" +
                           "\n".join("| " + " | ".join(r) + " |" for r in rows),
                           encoding="utf-8")

    def check(self):
        return compare(read_xlsx(self.xlsx, "Sheet", "Row", self.columns),
                       read_markdown(self.md, "Row", self.columns), self.columns)

    def test_correct_reordered_and_bad_identifiers(self):
        self.write_table([("JP", "c", "9007199254740993"),
                          ("NA", "a", "0001.20"), ("N/A", "b", "0002.30")])
        self.assertEqual(self.check()["review_rows"], 0)
        self.write_table([("", "a", "1.2"), ("N/A", "b", "0002.30"),
                          ("JP", "c", "9007199254740992")])
        result = self.check()
        self.assertEqual(result["review_rows"], 2)
        self.assertEqual(result["differences"][0]["xlsx_row"], 2)
        self.assertEqual(result["differences"][0]["columns"], ["ID", "Region"])
        self.assertEqual(result["differences"][1]["xlsx_row"], 5)

    def test_swapped_missing_and_extra(self):
        self.write_table([("NA", "a", "0002.30"), ("N/A", "b", "0001.20"),
                          ("XX", "new", "001")])
        result = self.check()
        self.assertEqual([x["status"] for x in result["differences"]],
                         ["changed_text", "changed_text", "missing_row", "extra_row"])

    def test_unsupported_sources_and_tables(self):
        self.write_table([("NA", "a", "0001.20"), ("NA", "a", "0001.20")])
        with self.assertRaises(ValueError):
            self.check()
        self.md.write_text("| Row | ID | Region |\n| - | --- | --- |\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.check()
        for val in (123, "=1+2", None, " x", "a|b"):
            with self.subTest(val=val):
                self.write_book([["a", val, "NA", 1]])
                with self.assertRaises(ValueError):
                    read_xlsx(self.xlsx, "Sheet", "Row", self.columns)

    def test_actual_cli_read_only_no_values_in_receipt(self):
        self.write_table([("NA", "a", "0001.20"), ("N/A", "b", "2.3"),
                          ("JP", "c", "9007199254740993")])
        before = [p.read_bytes() for p in (self.xlsx, self.md)]
        cmd = [sys.executable, str(Path(__file__).with_name("xlsx_text_receipt.py")),
               str(self.xlsx), str(self.md), "--sheet", "Sheet", "--key", "Row",
               "--text-column", "ID", "--text-column", "Region"]
        result = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(json.loads(result.stdout)["review_rows"], 1)
        self.assertNotIn("0002.30", result.stdout)
        self.assertNotIn("9007199254740993", result.stdout)
        self.assertEqual(before, [p.read_bytes() for p in (self.xlsx, self.md)])
        self.write_table([("NA", "a", "0001.20"), ("N/A", "b", "0002.30"),
                          ("JP", "c", "9007199254740993")])
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.xlsx.write_bytes(b"not an xlsx")
        self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
