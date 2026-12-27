import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class DemoTests(unittest.TestCase):
    def test_actual_demo_from_empty_folder(self):
        entry = Path(__file__).resolve().with_name("batchreceipt.py")
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, str(entry), "--demo"],
                                    cwd=tmp, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report["demo_ok"])
            self.assertTrue(report["temporary_artifacts_removed"])
            self.assertEqual(list(Path(tmp).iterdir()), [])
            cases = report["cases"]
            self.assertEqual([v["producer_exit"] for v in cases.values()], [0, 0, 0])
            self.assertEqual([v["retry_candidates"] for v in cases.values()], [[], ["b"], ["b"]])
            self.assertEqual(cases["wrong_identity"]["inputs"][1]["artifacts"][0]["status"],
                             "wrong_identity")

    def test_recovery_demo_from_unrelated_folder(self):
        entry = Path(__file__).resolve().with_name("batchreceipt.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "existing.txt"
            marker.write_bytes(b"leave me alone")
            result = subprocess.run([sys.executable, "-I", "-S", str(entry), "--demo-recovery"],
                                    cwd=root, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads(result.stdout)
            self.assertTrue(report["demo_ok"])
            self.assertTrue(report["temporary_artifacts_removed"])
            self.assertTrue(report["original_unchanged"])
            self.assertEqual(report["first"], {"producer_exit": 0, "receipt_exit": 1,
                                               "retry_candidates": ["b"]})
            self.assertEqual(report["selection"]["selected_paths"], ["b.json", "b.csv"])
            self.assertFalse(report["selection"]["producer_executed"])
            self.assertFalse(report["selection"]["retry_authorized"])
            self.assertTrue(report["selection"]["only_selection_created"])
            self.assertEqual([c["verification_exit"] for c in report["cases"].values()], [1, 0])
            self.assertEqual(report["cases"]["partial"]["unmatched_inputs"], ["b"])
            self.assertEqual(report["cases"]["complete"]["unmatched_inputs"], [])
            self.assertTrue(all(c["verification_read_only"] for c in report["cases"].values()))
            self.assertEqual(list(root.iterdir()), [marker])
            self.assertEqual(marker.read_bytes(), b"leave me alone")
            denied = subprocess.run([sys.executable, str(entry), "--demo-recovery", "--stage", "out"],
                                    cwd=root, capture_output=True, text=True, timeout=30)
            self.assertEqual(denied.returncode, 2)
            self.assertEqual(list(root.iterdir()), [marker])

    def test_demo_cannot_combine_with_other_flags(self):
        entry = Path(__file__).resolve().with_name("batchreceipt.py")
        result = subprocess.run([sys.executable, str(entry), "--demo", "--stage", "should-not-exist"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
