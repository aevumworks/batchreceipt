"""Actual Bash receipt exit and report preservation, without external services."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
BASH=shutil.which("bash")


@unittest.skipUnless(BASH and os.name=="posix","requires POSIX Bash")
class SaveReceiptShellTest(unittest.TestCase):
    def test_native_pipeline_and_saved_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            app=work/"batchreceipt.pyz"
            subprocess.run([sys.executable,ROOT/"scripts/build_zipapp.py","--out",app],
                           check=True,capture_output=True,timeout=20)
            def command(stage,mode):
                return [sys.executable,str(app),"--contract",str(ROOT/"example.json"),
                        "--stage",str(stage),"--",sys.executable,str(ROOT/"fixture.py"),"{out}",mode]
            # Explicitly demonstrate the status that a commonplace pipeline loses.
            naive=subprocess.run([BASH,"-c",'report=$1; shift; "$@" | tee "$report" >/dev/null',
                                  "bash",str(work/"naive.json"),*command(work/"naive","partial")],
                                 cwd=work,capture_output=True,text=True,timeout=20)
            self.assertEqual(naive.returncode,0,naive.stderr)
            self.assertFalse(json.loads((work/"naive.json").read_text())["ok"])
            for mode,expected,producer,retry in (("partial",1,0,["b"]),("all",0,0,[]),("failed",1,7,[])):
                report=work/("report-"+mode)
                p=subprocess.run([BASH,str(ROOT/"examples/save_receipt.sh"),str(report),
                                  *command(work/("stage-"+mode),mode)],
                                 cwd=work,capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,expected,p.stderr)
                data=json.loads((report/"receipt.json").read_text())
                self.assertEqual(json.loads(p.stdout),data)
                self.assertEqual(data["producer_exit"],producer)
                self.assertEqual(data["retry_candidates"],retry)
            old=work/"report-partial"; before=(old/"receipt.json").read_bytes()
            blocked=subprocess.run([BASH,str(ROOT/"examples/save_receipt.sh"),old,
                                    *command(work/"must-not-start","all")],
                                   cwd=work,capture_output=True,timeout=20)
            self.assertEqual(blocked.returncode,2)
            self.assertFalse((work/"must-not-start").exists())
            self.assertEqual((old/"receipt.json").read_bytes(),before)
