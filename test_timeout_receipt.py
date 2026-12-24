"""Local, single-process producer deadline integration."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROGRAM = Path(__file__).with_name("batchreceipt.py")


class TimeoutReceiptTests(unittest.TestCase):
    def test_timeout_preserves_completed_outputs_and_does_not_imply_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            contract = folder / "contract.json"
            contract.write_text(json.dumps({"version":1, "inputs":[
                {"id":name, "artifacts":[{"path":name+".txt","kind":"nonempty"}]}
                for name in ("a", "b")
            ]}), encoding="utf-8")
            producer = ("import pathlib,sys,time; out=pathlib.Path(sys.argv[1]); "
                        "(out/'a.txt').write_text('complete'); "
                        "(out/'b.txt').write_text('complete') if sys.argv[2]=='all' else None; "
                        "time.sleep(30) if sys.argv[2]!='fast' else "
                        "(out/'b.txt').write_text('complete')")
            def run(tag, timeout, mode):
                stage = folder / tag
                proc = subprocess.run([sys.executable,str(PROGRAM),"--contract",str(contract),
                                       "--stage",str(stage),"--timeout-seconds",timeout,"--",
                                       sys.executable,"-c",producer,"{out}",mode],
                                      capture_output=True,text=True,timeout=15)
                return proc.returncode,json.loads(proc.stdout),stage
            code, report, stage = run("partial","2","partial")
            self.assertEqual(code,1)
            self.assertTrue(report["producer_timed_out"])
            self.assertIsNone(report["producer_exit"])
            self.assertIsNone(report["launch_error"])
            self.assertEqual(report["retry_candidates"],["b"])
            self.assertEqual((stage/"a.txt").read_text(),"complete")
            self.assertFalse((stage/"b.txt").exists())
            code, report, _ = run("all","2","all")
            self.assertEqual(code,1)
            self.assertTrue(report["producer_timed_out"])
            self.assertEqual(report["retry_candidates"],[])
            code, report, _ = run("fast","2","fast")
            self.assertEqual(code,0)
            self.assertFalse(report["producer_timed_out"])
            for i,bad in enumerate(("0","nan","inf","86401")):
                code, report, stage = run("invalid"+str(i),bad,"fast")
                self.assertEqual(code,2)
                self.assertIn("preflight_error",report)
                self.assertFalse(stage.exists())
