import json
from pathlib import Path
import subprocess
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class NameResubmissionDemoTests(unittest.TestCase):
    def test_tampered_or_missing_fixture_stops_before_any_cli(self):
        from examples import try_xlsx_name_resubmission as demo
        for name,pin in demo.P.items():
            self.assertEqual(demo.sha(demo.D/name),pin,f"checkout changed pinned fixture {name}")
        with TemporaryDirectory() as td:
            target=Path(td)/"assets"
            shutil.copytree(demo.D,target)
            with patch.object(demo,"D",target),patch.object(demo,"invoke") as inv:
                changed=target/"wrong-local.xlsx"
                initial=changed.read_bytes()
                changed.write_bytes(initial+b"x")
                with self.assertRaises(ValueError):
                    demo.trial()
                inv.assert_not_called()
                changed.unlink()
                with self.assertRaises(FileNotFoundError):
                    demo.trial()
                inv.assert_not_called()

    def test_native_read_only_name_resubmission_demo(self):
        try:import openpyxl
        except ImportError:self.skipTest("requires workbook reader")
        expected=json.loads((ROOT/"examples/observed-xlsx-name-resubmission-demo.json").read_text(encoding="utf8"))
        for optimized in (False,True):
            r=subprocess.run([sys.executable,"-B"]+(["-O"] if optimized else [])+
                ["-m","examples.try_xlsx_name_resubmission"],cwd=ROOT,capture_output=True,timeout=90)
            self.assertEqual(r.returncode,0,r.stderr)
            self.assertEqual(json.loads(r.stdout),expected)
