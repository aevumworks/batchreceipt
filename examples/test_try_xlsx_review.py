import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec("pandas") and importlib.util.find_spec("openpyxl"),
                     "optional native spreadsheet dependencies")
class XlsxReviewTrial(unittest.TestCase):
    def test_native_trial(self):
        q=subprocess.run([sys.executable,"-B","-m","examples.try_xlsx_review","--json"],
                         cwd=ROOT,capture_output=True,timeout=60)
        self.assertEqual(q.returncode,0,q.stderr)
        expected=json.loads((ROOT/"examples"/"observed-xlsx-review-trial.json").read_text(encoding="utf-8"))
        self.assertEqual(json.loads(q.stdout),expected)

    def test_native_chart_trial_optimized(self):
        q=subprocess.run([sys.executable,"-O","-B","-m","examples.try_xlsx_review","--json","--with-chart"],
                         cwd=ROOT,capture_output=True,timeout=60)
        self.assertEqual(q.returncode,0,q.stderr)
        expected=json.loads((ROOT/"examples"/"observed-xlsx-chart-review-trial.json").read_text(encoding="utf-8"))
        r=json.loads(q.stdout)
        self.assertEqual(r,expected)
        self.assertEqual([row["exit"] for row in r["cases"]],[0,1,1,1,1])
        self.assertEqual([row["checks"]["chart-binding"] for row in r["cases"]],
                         ["match","match","match","different","different"])
        self.assertTrue(r["originals_preserved"])
        self.assertEqual(r["wrong_approval_pin_exit"],2)

    def test_require_is_not_an_optimized_assert(self):
        q=subprocess.run([sys.executable,"-O","-c","from examples.try_xlsx_review import require; require(False, 'fictional failed gate')"],
                         cwd=ROOT,capture_output=True,timeout=10)
        self.assertNotEqual(q.returncode,0)
        self.assertIn(b"fictional failed gate",q.stderr)
