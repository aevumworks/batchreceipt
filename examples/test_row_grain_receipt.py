import csv
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from row_grain_receipt import audit, read_counts

SCRIPT = Path(__file__).with_name("row_grain_receipt.py")


class GrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.before = self.root / "before.csv"
        self.after = self.root / "after.csv"

    def write(self, path, header, rows):
        with path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    def compare(self, *, output_key=None):
        return audit(read_counts(self.before, "id"),
                     read_counts(self.after, output_key or "id"))

    def test_actual_sqlite_cancellation(self):
        source = [("a", "X", 100), ("b", "Y", 100), ("c", "Z", 50)]
        with sqlite3.connect(":memory:") as db:
            db.execute("create table events(id text primary key, code text, amount integer)")
            db.execute("create table catalog(code text, name text)")
            db.executemany("insert into events values (?,?,?)", source)
            db.executemany("insert into catalog values (?,?)",
                           [("X", "x1"), ("X", "x2"), ("Z", "z")])
            output = db.execute("select e.id, e.amount, c.name from events e join catalog c on e.code=c.code").fetchall()
        self.assertEqual(len(source), len(output))
        self.assertEqual(sum(r[2] for r in source), sum(r[1] for r in output))
        self.write(self.before, ["id", "code", "amount"], source)
        self.write(self.after, ["id", "amount", "name"], output)
        result = self.compare()
        self.assertEqual(result["missing"], ["b"])
        self.assertEqual(result["expanded"], {"a": 2})
        self.assertEqual(result["review_count"], 2)

    def test_exact_text_reordered_renamed(self):
        ids = ["0001", "1", "a,b", "多行\nID", " x", "x"]
        self.write(self.before, ["id"], [(x,) for x in ids])
        self.write(self.after, ["source_id"], [(x,) for x in reversed(ids)])
        self.assertEqual(self.compare(output_key="source_id")["review_count"], 0)

    def test_unexpected_multiplicity_and_conservation(self):
        self.write(self.before, ["id"], [("a",), ("b",)])
        self.write(self.after, ["id"], [("a",), ("a",), ("a",), ("c",), ("c",)])
        r = self.compare()
        self.assertEqual(r["unexpected"], {"c": 2})
        self.assertEqual(r["expanded"], {"a": 3})
        self.assertEqual(r["output_count"]-r["source_count"],
                         r["extra_copies"]+r["unexpected_rows"]-r["missing_rows"])

    def test_empty_output(self):
        self.write(self.before, ["id"], [("a",)])
        self.write(self.after, ["id"], [])
        self.assertEqual(self.compare()["missing"], ["a"])

    def test_invalid_source(self):
        self.write(self.after, ["id"], [("a",)])
        for rows in ([], [("a",), ("a",)]):
            self.write(self.before, ["id"], rows)
            with self.assertRaises(ValueError):
                self.compare()

    def test_invalid_output(self):
        self.write(self.before, ["id"], [("a",)])
        for raw in ("id\n\n", "id\n ,\n", "wrong\na\n", "id,id\na,b\n", "id\n\"unterminated\n", "id\na,b\n"):
            with self.subTest(raw=raw):
                self.after.write_text(raw, encoding="utf-8")
                with self.assertRaises((ValueError, csv.Error)):
                    self.compare()

    def test_cli_codes_and_readonly(self):
        self.write(self.before, ["id"], [("a",), ("b",)])
        original = self.before.read_bytes()
        cases = [([("a",), ("b",)], 0), ([("a",), ("a",)], 1), ([("",)], 2)]
        for rows, code in cases:
            self.write(self.after, ["id"], rows)
            after_original = self.after.read_bytes()
            p = subprocess.run([sys.executable, str(SCRIPT), str(self.before), str(self.after), "--key", "id"], text=True, capture_output=True)
            self.assertEqual(p.returncode, code, p.stderr)
            if code < 2:
                self.assertIn("review_count", json.loads(p.stdout))
            self.assertEqual(self.before.read_bytes(), original)
            self.assertEqual(self.after.read_bytes(), after_original)

if __name__ == "__main__":
    unittest.main()
