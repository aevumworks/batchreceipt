import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

PROGRAM=Path(__file__).resolve().with_name("batchreceipt.py")


class VerifyStageTests(unittest.TestCase):
    def test_existing_stage_only_no_producer_claim_or_modification(self):
        with TemporaryDirectory() as td:
            root=Path(td);stage=root/"received";stage.mkdir()
            approved=b"{}"
            payload=stage/"a.json";payload.write_bytes(approved)
            raw=json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[
                {"path":"a.json","kind":"json","expected_sha256":hashlib.sha256(approved).hexdigest()}]}]}).encode()
            plan=root/"plan.json";plan.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            command=[sys.executable,PROGRAM,"--verify-stage","--contract",plan,"--stage",stage,
                     "--require-contract-sha256",pin]
            def verify(expected):
                before={p.name:p.read_bytes() for p in stage.iterdir() if p.is_file()}
                proc=subprocess.run(command,capture_output=True,text=True,timeout=20)
                self.assertEqual(proc.returncode,expected,proc.stderr)
                result=json.loads(proc.stdout)
                self.assertEqual(result["producer_executed"],False)
                self.assertNotIn("producer_exit",result)
                self.assertNotIn("ok",result)
                self.assertEqual(result["artifacts_match"],expected==0)
                self.assertEqual(result["contract_sha256"],pin)
                self.assertEqual({p.name:p.read_bytes() for p in stage.iterdir() if p.is_file()},before)
                self.assertEqual(plan.read_bytes(),raw)
                return result
            self.assertEqual(verify(0)["retry_candidates"],[])
            payload.write_bytes(b"[]")
            self.assertEqual(verify(1)["retry_candidates"],["a"])
            payload.write_bytes(approved)
            (stage/"extra").touch()
            self.assertEqual(verify(1)["stage_inventory"]["unexpected_files"],["extra"])
            (stage/"extra").unlink()
            payload.unlink()
            self.assertEqual(verify(1)["stage_inventory"]["missing_files"],["a.json"])
            self.assertEqual(set(root.iterdir()),{plan,stage})
            refused=subprocess.run(command+["--",sys.executable,"-c","raise SystemExit(9)"],
                                   capture_output=True,text=True,timeout=20)
            self.assertEqual(refused.returncode,2)
            self.assertFalse(payload.exists())
            self.assertEqual(plan.read_bytes(),raw)

    def test_refuse_missing_stage_wrong_pin_and_optional_alias(self):
        with TemporaryDirectory() as td:
            root=Path(td);stage=root/"stage";plan=root/"plan.json"
            raw=json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[
                {"path":"a"},{"path":"b"}]}]}).encode()
            plan.write_bytes(raw)
            cmd=[sys.executable,PROGRAM,"--verify-stage","--contract",plan,"--stage",stage]
            result=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertFalse(stage.exists())
            stage.mkdir();(stage/"a").write_bytes(b"x");(stage/"b").write_bytes(b"x")
            result=subprocess.run(cmd+["--require-contract-sha256","0"*64],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,2,result.stderr)
            self.assertFalse(json.loads(result.stdout)["artifacts_match"])
            result=subprocess.run(cmd+["--require-distinct-files"],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(json.loads(result.stdout)["file_identities"]["alias_groups"],[])

    def test_artifact_recheck_does_not_rehabilitate_failed_producer(self):
        with TemporaryDirectory() as td:
            root=Path(td);stage=root/"stage";plan=root/"plan.json"
            plan.write_text(json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[{"path":"a"}]}]}))
            result=subprocess.run([sys.executable,PROGRAM,"--contract",plan,"--stage",stage,
                "--",sys.executable,"-c","from pathlib import Path;import sys;Path(sys.argv[1],'a').touch();sys.exit(7)",
                "{out}"],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,1)
            self.assertEqual(json.loads(result.stdout)["producer_exit"],7)
            result=subprocess.run([sys.executable,PROGRAM,"--verify-stage","--contract",plan,"--stage",stage],
                                  capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,0,result.stderr)
            review=json.loads(result.stdout)
            self.assertTrue(review["artifacts_match"])
            self.assertFalse(review["producer_executed"])
            self.assertNotIn("producer_exit",review)
            self.assertNotIn("ok",review)
