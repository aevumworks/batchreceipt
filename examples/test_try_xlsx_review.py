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
