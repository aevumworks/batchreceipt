import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]


class BatchRecoveryTrialTests(unittest.TestCase):
    def test_install_free_actual_command(self):
        proc=subprocess.run([sys.executable,"-S","-B","-m","examples.try_batch_recovery"],
                            cwd=ROOT,capture_output=True,timeout=45)
        self.assertEqual(proc.returncode,0,proc.stderr)
        report=json.loads(proc.stdout)
        self.assertEqual(report["candidate_ids"],["two"])
        self.assertEqual([report["wrong_recovery_exit"],report["complete_recovery_exit"],
                          report["existing_destination_exit"]],[1,0,2])
        self.assertTrue(report["preserved_originals"])
        self.assertFalse(report["retry_authorized"])
        self.assertEqual(report["network_requests"],0)
