"""Exact inventory is opt-in and separate from each input's delivery status."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from batchreceipt import run_contract

PROGRAM = Path(__file__).with_name("batchreceipt.py")


class ExactStageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.contract = self.root / "contract.json"
        self.inputs = [{"id": "a", "artifacts": [{"path": "nested/a.txt", "kind": "nonempty"}]}]
        self.contract.write_text(json.dumps({"version": 1, "inputs": self.inputs}), encoding="utf-8")

    def cli(self, name, producer, exact=True):
        stage = self.root / name
        cmd = [sys.executable, str(PROGRAM), "--contract", str(self.contract),
               "--stage", str(stage)]
        if exact:
            cmd.append("--exact-stage")
        p = subprocess.run(cmd + ["--", sys.executable, "-c", producer, "{out}"],
                           capture_output=True, text=True, timeout=15)
        return p.returncode, json.loads(p.stdout), stage

    def test_extra_hidden_and_nested_files_not_retry_candidates(self):
        producer = """from pathlib import Path
import sys
s=Path(sys.argv[1]); (s/'nested').mkdir(); (s/'nested/a.txt').write_text('ok')
(s/'nested/extra.txt').write_text('oops'); (s/'.hidden').write_text('extra')
(s/'empty').mkdir()
"""
        code, report, _ = self.cli("legacy", producer, exact=False)
        self.assertEqual(code, 0)
        self.assertNotIn("stage_inventory", report)
        code, report, stage = self.cli("exact", producer)
        self.assertEqual(code, 1)
        self.assertEqual(report["producer_exit"], 0)
        self.assertTrue(report["inputs"][0]["ok"])
        self.assertEqual(report["retry_candidates"], [])
        self.assertEqual(report["stage_inventory"], {"complete": True,
                         "expected_count": 1, "observed_regular_count": 3,
                         "unexpected_files": [".hidden", "nested/extra.txt"],
                         "missing_files": [], "unsupported_entries": []})
        self.assertEqual((stage/".hidden").read_text(), "extra")

    def test_complete_inventory_and_wrong_spelling(self):
        code, report, _ = self.cli("exact", """from pathlib import Path
import sys
s=Path(sys.argv[1]); (s/'nested').mkdir(); (s/'nested/a.txt').write_text('ok')
(s/'empty').mkdir()
""")
        self.assertEqual(code, 0)
        self.assertTrue(report["stage_inventory"]["complete"])
        code, report, _ = self.cli("case", """from pathlib import Path
import sys
s=Path(sys.argv[1]); (s/'nested').mkdir(); (s/'nested/A.txt').write_text('ok')
""")
        self.assertEqual(code, 1)
        self.assertEqual(report["stage_inventory"]["unexpected_files"], ["nested/A.txt"])
        self.assertEqual(report["stage_inventory"]["missing_files"], ["nested/a.txt"])
        self.assertEqual(report["retry_candidates"], ["a"])

    def test_linked_directory_never_counted(self):
        outside = self.root/"outside"; outside.mkdir(); (outside/"a.txt").write_text("old")
        try:
            (self.root/"link-test").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlink unavailable")
        code, report, _ = self.cli("link", f"""from pathlib import Path
import sys
s=Path(sys.argv[1]); (s/'nested').symlink_to(Path({str(outside)!r}), target_is_directory=True)
""")
        self.assertEqual(code, 1)
        self.assertEqual(report["stage_inventory"]["unsupported_entries"], ["nested"])
        self.assertEqual(report["stage_inventory"]["observed_regular_count"], 0)
        self.assertEqual(report["retry_candidates"], ["a"])
        self.assertEqual((outside/"a.txt").read_text(), "old")

    def test_extra_link_alone_fails_despite_complete_expected_inventory(self):
        outside = self.root/"outside-extra"; outside.mkdir()
        (outside/"a.txt").write_text("old")
        try:
            (self.root/"link-probe").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("directory symlink unavailable")
        code, report, _ = self.cli("extra-link", f"""from pathlib import Path
import sys
s=Path(sys.argv[1]); (s/'nested').mkdir(); (s/'nested/a.txt').write_text('ok')
(s/'.link').symlink_to(Path({str(outside)!r}), target_is_directory=True)
""")
        self.assertEqual(code, 1)
        self.assertEqual(report["producer_exit"], 0)
        self.assertTrue(report["inputs"][0]["ok"])
        self.assertEqual(report["retry_candidates"], [])
        inventory = report["stage_inventory"]
        self.assertTrue(inventory["complete"])
        self.assertEqual(inventory["unexpected_files"], [])
        self.assertEqual(inventory["missing_files"], [])
        self.assertEqual(inventory["unsupported_entries"], [".link"])
        self.assertEqual((outside/"a.txt").read_text(), "old")

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFO")
    def test_extra_fifo_is_not_opened_or_accepted(self):
        code, report, _ = self.cli("extra-fifo", """from pathlib import Path
import os,sys
s=Path(sys.argv[1]); (s/'nested').mkdir(); (s/'nested/a.txt').write_text('ok')
os.mkfifo(s/'pipe')
""")
        self.assertEqual(code, 1)
        self.assertTrue(report["inputs"][0]["ok"])
        self.assertEqual(report["retry_candidates"], [])
        self.assertEqual(report["stage_inventory"]["unsupported_entries"], ["pipe"])

    def test_inventory_error_not_success_or_false_empty_list(self):
        with patch("batchreceipt.scan_stage", side_effect=PermissionError("unavailable")):
            result = run_contract(self.inputs, self.root/"failed",
                                  [sys.executable, "-c", "pass", "{out}"], exact_stage=True)
        self.assertFalse(result["ok"])
        self.assertFalse(result["stage_inventory"]["complete"])
        self.assertIsNone(result["stage_inventory"]["missing_files"])
        self.assertIsNone(result["stage_inventory"]["unexpected_files"])
        self.assertEqual(result["inputs"][0]["artifacts"][0]["status"], "inventory_unavailable")
