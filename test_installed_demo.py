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

    def test_demo_cannot_combine_with_other_flags(self):
        entry = Path(__file__).resolve().with_name("batchreceipt.py")
        result = subprocess.run([sys.executable, str(entry), "--demo", "--stage", "should-not-exist"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
