import importlib.util
import itertools
import json
from pathlib import Path
import unittest


CAPTURE = Path(__file__).with_name("arrow-copy-close") / "capture-25.0.1.json"


class ArrowCopyCloseTests(unittest.TestCase):
    def check_receipts(self, report):
        roster = {
            (shape, fail, threads, stale)
            for shape in ("file", "directory")
            for fail, threads, stale in itertools.product(
                (False, True, "middle") if shape == "directory" else (False, True),
                (False, True),
                (False, True),
            )
        }
        cases = report["cases"]
        self.assertEqual(len(cases), len(roster))
        self.assertEqual(
            {(c["shape"], c["fail"], c["threads"], c["stale"]) for c in cases},
            roster,
        )
        for case in cases:
            with self.subTest(case=case):
                expected = {
                    f"{i}.txt": (bytes([65 + i]) * 11).hex()
                    for i in range(3 if case["shape"] == "directory" else 1)
                }
                self.assertEqual(case["expected"], expected)
                actual = case["actual"]
                wrong = sorted(k for k, v in expected.items() if actual.get(k) != v)
                self.assertEqual(case["retry_candidates"], wrong)
                self.assertEqual(case["receipt_exit"], int(bool(wrong)))
                if not case["fail"]:
                    self.assertIsNone(case["error"])
                    self.assertEqual(actual, expected)

    def test_archived_capture(self):
        report = json.loads(CAPTURE.read_text(encoding="utf-8"))
        self.check_receipts(report)
        self.assertEqual(report["pyarrow"], "25.0.1")
        self.assertEqual(sum(c["error"] is None and c["receipt_exit"] == 1
                             for c in report["cases"]), 12)
        mixed = [c for c in report["cases"] if c["fail"] == "middle"]
        self.assertEqual(len(mixed), 4)
        for case in mixed:
            self.assertEqual(case["retry_candidates"], ["1.txt"])
            self.assertEqual(case["actual"]["0.txt"], case["expected"]["0.txt"])
            self.assertEqual(case["actual"]["2.txt"], case["expected"]["2.txt"])

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "PyArrow is optional")
    def test_native_actual_delivery(self):
        from examples.arrow_copy_close_receipt import run

        report = json.loads(json.dumps(run()))
        self.check_receipts(report)
        if report["pyarrow"] == "25.0.1":
            self.assertEqual(report, json.loads(CAPTURE.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
