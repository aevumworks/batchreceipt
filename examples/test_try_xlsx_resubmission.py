import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class ResubmissionDemoTests(unittest.TestCase):
    def test_native_read_only_resubmission_demo(self):
        try:import openpyxl
        except ImportError:self.skipTest("requires workbook reader")
        expected=json.loads((ROOT/"examples/observed-xlsx-resubmission-demo.json").read_text(encoding="utf8"))
        for optimized in (False,True):
            r=subprocess.run([sys.executable,"-B"]+(["-O"] if optimized else [])+
                ["-m","examples.try_xlsx_resubmission","--json"],cwd=ROOT,capture_output=True,timeout=90)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout),expected)
