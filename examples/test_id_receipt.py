import csv
import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).with_name("id_receipt.py")

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.a = pathlib.Path(self.tmp.name) / "a.csv"
        self.b = pathlib.Path(self.tmp.name) / "b.csv"
    def write(self, path, rows, encoding="utf-8"):
        with path.open("w", newline="", encoding=encoding) as f:
            csv.writer(f).writerows([["row", "id"], *rows])
    def run_cli(self, key="row", *extra):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.a), str(self.b),
                               "--key", key, "--id", "id", *extra], capture_output=True, text=True)
    def compare(self, a, b, expected, flags=None):
        self.write(self.a, a, "utf-8-sig")
        self.write(self.b, b)
        r = self.run_cli()
        self.assertEqual(r.returncode, expected, r.stderr)
        if flags is not None:
            self.assertEqual([row["flags"] for row in json.loads(r.stdout)["rows"]], flags)
    def test_reordered_quoted_multiline(self):
        a = [("甲", '00,73"'), ("b", "A\nB")]
        self.compare(a, a[::-1], 0, [[], []])
    def test_swapped_ids(self):
        self.compare([("a","001"),("b","002")], [("a","002"),("b","001")], 1,
                     [["changed_id"],["changed_id"]])
    def test_lost_digits(self):
        self.compare([("a","9007199254740992"),("b","9007199254740993")],
                     [("a","9007199254740992"),("b","9007199254740992")], 1,
                     [["duplicate_destination_id"],["changed_id","duplicate_destination_id"]])
    def test_new_and_deleted(self):
        self.compare([("a","1")],[("b","1")],1,[["missing_row"],["new_row"]])
    def test_blank(self):
        self.compare([("a","")],[("a","")],1,[["blank_id"]])
    def test_duplicates(self):
        self.compare([("a","1"),("a","2")],[("a","1")],2)
    def test_malformed(self):
        self.a.write_text("row,id\na\n")
        self.write(self.b, [("a","1")])
        self.assertEqual(self.run_cli().returncode,2)
    def test_invalid_column(self):
        self.write(self.a,[("a","1")])
        self.write(self.b,[("a","1")])
        self.assertEqual(self.run_cli("id").returncode,2)
    def test_empty_both(self):
        self.compare([], [], 2)
    def test_empty_after(self):
        self.compare([("a", "1")], [], 1, [["missing_row"]])
    def test_header_duplicate(self):
        self.a.write_text("row,id,id\na,1,2\n")
        self.write(self.b, [("a","1")])
        self.assertEqual(self.run_cli().returncode, 2)
    def test_blank_lines_are_malformed(self):
        self.a.write_text("row,id\na,1\n\nb,2\n")
        self.write(self.b, [("a","1"), ("b","2")])
        self.assertEqual(self.run_cli().returncode, 2)
    def test_whitespace(self):
        self.compare([("a","  ")], [("a","  ")], 1, [["blank_id"]])
        self.compare([("  ","1")], [("  ","1")], 2)
        self.compare([("a"," 1")], [("a","1")], 1, [["changed_id"]])
    def test_repeated_ids_opt_in(self):
        rows = [("a","SKU"), ("b","SKU")]
        self.write(self.a, rows)
        self.write(self.b, rows)
        self.assertEqual(self.run_cli().returncode, 1)
        self.assertEqual(self.run_cli("row", "--allow-repeated-ids").returncode, 0)
        self.write(self.b, [("a","SKU"),("a","SKU")])
        self.assertEqual(self.run_cli("row", "--allow-repeated-ids").returncode, 2)
    @unittest.skipUnless(importlib.util.find_spec("pandas"), "pandas optional")
    def test_pandas_roundtrip(self):
        import pandas as pd
        rows = [("a","00073"),("b","73"),("c","9007199254740992"),
                ("d","9007199254740993"),("e","0012"),("f","")]
        self.write(self.a,rows)
        pd.read_csv(self.a).to_csv(self.b,index=False)
        bad = self.run_cli()
        self.assertEqual(bad.returncode,1,bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["review_count"],6)
        pd.read_csv(self.a,dtype={"id":"string"},keep_default_na=False).to_csv(self.b,index=False)
        good = self.run_cli()
        self.assertEqual(good.returncode,1,good.stderr) # blank remains a review
        self.assertEqual(json.loads(good.stdout)["review_count"],1)

if __name__ == "__main__":
    unittest.main()
