import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ACTION = Path(__file__).with_name("scripts") / "action_verify.py"


class ActionVerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stage = self.root / "stage ; with spaces"
        self.stage.mkdir()
        (self.stage / "a.txt").write_bytes(b"approved")
        (self.stage / "b.txt").write_bytes(b"second")
        self.contract = self.root / "approved.json"
        self.contract.write_text(json.dumps({"version": 1, "inputs": [
            {"id": "a", "artifacts": [{"path": "a.txt", "kind": "nonempty"}]},
            {"id": "b", "artifacts": [{"path": "b.txt", "kind": "nonempty"}]}]}), encoding="utf8")
        self.env = dict(os.environ, GITHUB_WORKSPACE=str(self.root),
            GITHUB_OUTPUT=str(self.root / "runner-output"), BATCH_CONTRACT="approved.json",
            BATCH_CONTRACT_PIN=hashlib.sha256(self.contract.read_bytes()).hexdigest(),
            BATCH_STAGE=self.stage.name, BATCH_REPORT="receipt.json")

    def call(self, code, **overrides):
        env = dict(self.env, **overrides)
        p = subprocess.run([sys.executable, "-I", "-S", "-B", str(ACTION)],
                           env=env, capture_output=True, timeout=15)
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertTrue((self.root / "runner-output").read_text().endswith(
            f"exit-code={code}\nverdict={ {0:'matched',1:'differs',2:'unavailable'}[code]}\n"))
        path = self.root / "receipt.json"
        return json.loads(path.read_text()) if path.exists() else None

    def test_exact_and_no_overwrite(self):
        report = self.call(0)
        self.assertTrue(report["artifacts_match"])
        self.assertFalse(report["producer_executed"])
        old = (self.root / "receipt.json").read_bytes()
        self.call(2)
        self.assertEqual((self.root / "receipt.json").read_bytes(), old)
        self.assertEqual((self.stage / "a.txt").read_bytes(), b"approved")

    def test_missing_input_and_candidate(self):
        (self.stage / "b.txt").unlink()
        report = self.call(1)
        self.assertEqual(report["retry_candidates"], ["b"])
        self.assertEqual(report["stage_inventory"]["missing_files"], ["b.txt"])
        self.assertFalse(report["producer_executed"])

    def test_wrong_pin(self):
        report = self.call(2, BATCH_CONTRACT_PIN="0" * 64)
        self.assertIn("preflight_error", report)

    def test_report_inside_stage(self):
        self.assertIsNone(self.call(2, BATCH_REPORT=self.stage.name + "/receipt.json"))
        self.assertFalse((self.stage / "receipt.json").exists())

    def test_outside_workspace_and_dotgit(self):
        self.assertIsNone(self.call(2, BATCH_REPORT="../receipt.json"))
        self.assertIsNone(self.call(2, BATCH_REPORT=".git/config"))

    def test_hardlink_alias(self):
        (self.stage / "b.txt").unlink()
        try:
            os.link(self.stage / "a.txt", self.stage / "b.txt")
        except OSError:
            self.skipTest("hard links unavailable")
        report = self.call(1)
        self.assertEqual(report["file_identities"]["alias_groups"], [["a.txt", "b.txt"]])
