import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from census_join_replay import run


class CensusJoinReplayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "snapshot.csv"
        self.header = [
            "SUMLEV",
            "STATE",
            "COUNTY",
            "STNAME",
            "CTYNAME",
            "POPESTIMATE2024",
        ]
        self.rows = [
            ("040", "01", "000", "State 1", "State 1", "1000"),
            ("050", "01", "001", "State 1", "Same County", "100"),
            ("050", "02", "001", "State 2", "Same County", "200"),
            ("050", "02", "002", "State 2", "Other County", "50"),
        ]

    def write(self, rows, header=None):
        with self.path.open("w", encoding="latin-1", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(header or self.header)
            writer.writerows(rows)

    def test_fanout_and_dedup(self):
        self.write(self.rows)
        raw = self.path.read_bytes()
        results = run(self.path)
        self.assertEqual(results["source_count"], 3)
        self.assertEqual(results["source_population"], 350)
        bad = results["cases"]["name_only"]
        self.assertEqual(
            (bad["output_count"], bad["grain_review"], bad["wrong_lookup_ids"]),
            (5, 2, 2),
        )
        dedup = results["cases"]["name_deduplicated"]
        self.assertEqual(
            (dedup["output_count"], dedup["grain_review"], dedup["wrong_lookup_ids"]),
            (3, 0, 1),
        )
        self.assertEqual(dedup["joined_population"], 350)
        correct = results["cases"]["full_geoid"]
        self.assertEqual(
            (
                correct["output_count"],
                correct["grain_review"],
                correct["wrong_lookup_ids"],
            ),
            (3, 0, 0),
        )
        self.assertEqual(self.path.read_bytes(), raw)

    def test_invalid_source(self):
        for rows in (
            self.rows + [self.rows[1]],
            self.rows[:1],
            [("050", "1", "001", "A", "B", "0")],
            [("050", "01", "001", "A", "B", "-1")],
        ):
            self.write(rows)
            with self.assertRaises(ValueError):
                run(self.path)

    def test_invalid_header(self):
        self.write(self.rows, ["wrong"] * 6)
        with self.assertRaises(ValueError):
            run(self.path)

    def test_cli(self):
        self.write(self.rows)
        script = Path(__file__).with_name("census_join_replay.py")
        p = subprocess.run(
            [sys.executable, str(script), str(self.path)],
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(
            json.loads(p.stdout)["cases"]["name_deduplicated"]["wrong_lookup_ids"], 1
        )
        p = subprocess.run(
            [sys.executable, str(script), str(self.path.with_name("absent.csv"))],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode, 2)
        self.assertIn("Cannot replay", p.stderr)


if __name__ == "__main__":
    unittest.main()
