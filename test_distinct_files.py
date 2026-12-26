"""Same bytes and path inventory do not establish distinct file identities."""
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


class DistinctFilesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.inputs = [{"id": name, "artifacts": [{"path": name+".txt", "kind": "nonempty"}]}
                       for name in ("a", "b")]
        self.contract = self.root/"contract.json"
        self.contract.write_text(json.dumps({"version": 1, "inputs": self.inputs}))

    def run_case(self, name, second, strict=True):
        stage = self.root/name
        producer = ("import os,sys; from pathlib import Path; p=Path(sys.argv[1]); "
                    "(p/'a.txt').write_text('same'); "+second)
        cmd = [sys.executable, PROGRAM, "--contract", self.contract,
               "--stage", stage, "--exact-stage"]
        if strict:
            cmd.append("--require-distinct-files")
        proc = subprocess.run(cmd+["--", sys.executable, "-c", producer, "{out}"],
                              capture_output=True, text=True, timeout=20)
        return proc.returncode, json.loads(proc.stdout), stage

    def test_equal_bytes_different_files(self):
        code, result, stage = self.run_case("separate", "(p/'b.txt').write_text('same')")
        if not (stage/"a.txt").stat().st_ino:
            self.skipTest("filesystem does not expose file identity")
        self.assertEqual(code, 0)
        self.assertEqual(result["file_identities"],
                         {"complete": True, "expected_count": 2, "alias_groups": []})
        self.assertEqual((stage/"a.txt").read_bytes(), (stage/"b.txt").read_bytes())

    def test_aliases_fail_only_opt_in_gate(self):
        probe = self.root/"probe"; probe.write_text("probe")
        try:
            os.link(probe, self.root/"alias")
        except OSError:
            self.skipTest("hard links unavailable")
        if not probe.stat().st_ino:
            self.skipTest("filesystem does not expose file identity")
        producer = "os.link(p/'a.txt',p/'b.txt')"
        code, legacy, _ = self.run_case("legacy", producer, strict=False)
        self.assertEqual(code, 0)
        self.assertNotIn("file_identities", legacy)
        code, result, stage = self.run_case("strict", producer)
        self.assertEqual(code, 1)
        self.assertEqual(result["producer_exit"], 0)
        self.assertTrue(all(row["ok"] for row in result["inputs"]))
        self.assertEqual(result["retry_candidates"], [])
        self.assertEqual(result["stage_inventory"]["missing_files"], [])
        self.assertEqual(result["stage_inventory"]["unexpected_files"], [])
        self.assertEqual(result["file_identities"],
                         {"complete": True, "expected_count": 2,
                          "alias_groups": [["a.txt", "b.txt"]]})
        self.assertTrue((stage/"a.txt").samefile(stage/"b.txt"))
        (stage/"a.txt").write_text("edited")
        self.assertEqual((stage/"b.txt").read_text(), "edited")

    def test_no_identity_evidence_is_not_success(self):
        code, result, _ = self.run_case("missing", "pass")
        self.assertEqual(code, 1)
        self.assertEqual(result["retry_candidates"], ["b"])
        self.assertEqual(result["file_identities"],
                         {"complete": False, "expected_count": 2, "alias_groups": None})
        with patch("batchreceipt.distinct_files", side_effect=OSError("unavailable")):
            result = run_contract(self.inputs, self.root/"unavailable",
                                  [sys.executable, "-c",
                                   "from pathlib import Path; import sys; p=Path(sys.argv[1]); "
                                   "(p/'a.txt').write_text('a'); (p/'b.txt').write_text('b')", "{out}"],
                                  require_distinct_files=True)
        self.assertFalse(result["ok"])
        self.assertIsNone(result["file_identities"]["alias_groups"])
        self.assertEqual(result["retry_candidates"], [])
