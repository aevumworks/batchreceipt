"""Integration test for the two existing CLI receipts, not another join engine."""

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent


class JoinWorkflowTest(unittest.TestCase):
    def test_grain_then_identity(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            original, joined = root / "before.csv", root / "after.csv"

            def write(path, rows):
                with path.open("w", encoding="utf-8", newline="") as f:
                    w = csv.writer(f)
                    w.writerow(["id", "lookup_id"])
                    w.writerows(rows)

            write(original, [("a", "01001"), ("b", "02001")])
            initial = original.read_bytes()
            cases = [
                ([("a", "01001"), ("a", "02001"), ("b", "02001")], 1, 2, None),
                ([("a", "01001"), ("b", "01001")], 0, 1, 1),
                ([("a", "01001"), ("b", "02001")], 0, 0, 0),
            ]
            for rows, grain_exit, identity_exit, changes in cases:
                with self.subTest(rows=rows):
                    write(joined, rows)
                    output = joined.read_bytes()
                    grain = subprocess.run(
                        [
                            sys.executable,
                            str(EXAMPLES / "row_grain_receipt.py"),
                            str(original),
                            str(joined),
                            "--key",
                            "id",
                        ],
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    identity = subprocess.run(
                        [
                            sys.executable,
                            str(EXAMPLES / "id_receipt.py"),
                            str(original),
                            str(joined),
                            "--key",
                            "id",
                            "--id",
                            "lookup_id",
                            "--allow-repeated-ids",
                        ],
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(grain.returncode, grain_exit)
                    self.assertEqual(identity.returncode, identity_exit)
                    if changes is not None:
                        self.assertEqual(
                            sum(
                                "changed_id" in r["flags"]
                                for r in json.loads(identity.stdout)["rows"]
                            ),
                            changes,
                        )
                    self.assertEqual(original.read_bytes(), initial)
                    self.assertEqual(joined.read_bytes(), output)
