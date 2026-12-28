import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]

class XlsxBatchDemoTests(unittest.TestCase):
    def test_native_included_workbooks_read_only(self):
        try:import openpyxl
        except ImportError:self.skipTest("requires openpyxl for actual stored cells")
        expected=json.loads((ROOT/"examples/observed-xlsx-batch-demo.json").read_text(encoding="utf8"))
        for optimized in (False,True):
            r=subprocess.run([sys.executable,"-B",*(["-O"] if optimized else []),
                              "-m","examples.try_xlsx_batch","--json"],cwd=ROOT,
                             capture_output=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout),expected)
