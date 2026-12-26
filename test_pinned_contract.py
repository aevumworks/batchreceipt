import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

PROGRAM = Path(__file__).resolve().with_name("batchreceipt.py")


class PinnedContractTests(unittest.TestCase):
    def test_wrong_valid_plan_refused_before_stage_and_producer(self):
        with TemporaryDirectory() as td:
            root=Path(td)
            approved={"version":1,"inputs":[{"id":"a","artifacts":[{"path":"a.json","kind":"json",
                         "expected_sha256":hashlib.sha256(b"{}").hexdigest()}]}]}
            raw=json.dumps(approved).encode()
            pin=hashlib.sha256(raw).hexdigest()
            path=root/"plan.json"
            stale={"version":1,"inputs":[{"id":"a","artifacts":[{"path":"a.json","kind":"json"}]}]}
            path.write_text(json.dumps(stale),encoding="utf-8")
            marker=root/"producer"
            code=("from pathlib import Path;import sys;Path(sys.argv[1]).touch();"
                  "Path(sys.argv[2],'a.json').write_bytes(b'[]')")
            def run(stage,*flags):
                return subprocess.run([sys.executable,PROGRAM,"--contract",path,"--stage",root/stage,
                                       *flags,"--",sys.executable,"-c",code,marker,"{out}"],
                                      capture_output=True,text=True,timeout=20)
            legacy=run("legacy")
            self.assertEqual(legacy.returncode,0,legacy.stderr)
            marker.unlink()
            for bad in (pin,"A"*64,"",pin[:-1]):
                result=run("blocked","--require-contract-sha256",bad)
                self.assertEqual(result.returncode,2,result.stderr)
                self.assertFalse((root/"blocked").exists())
                self.assertFalse(marker.exists())
            path.write_bytes(raw)
            result=run("approved","--require-contract-sha256",pin)
            self.assertEqual(result.returncode,1,result.stderr)
            receipt=json.loads(result.stdout)
            self.assertEqual(receipt["contract_sha256"],pin)
            self.assertEqual(receipt["retry_candidates"],["a"])
            self.assertTrue(marker.exists())

    def test_preflight_pins_exact_bytes_even_when_json_same(self):
        with TemporaryDirectory() as td:
            root=Path(td);path=root/"contract.json"
            raw=b'{"version":1,"inputs":[{"id":"a","artifacts":[{"path":"a"}]}]}\r\n'
            pin=hashlib.sha256(raw).hexdigest()
            path.write_bytes(raw)
            command=[sys.executable,PROGRAM,"--validate-contract",path,
                     "--require-contract-sha256",pin]
            p=subprocess.run(command,capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,0,p.stderr)
            self.assertEqual(json.loads(p.stdout)["contract_sha256"],pin)
            self.assertEqual(path.read_bytes(),raw)
            path.write_bytes(raw.replace(b"\r\n",b"\n"))
            p=subprocess.run(command,capture_output=True,text=True,timeout=20)
            self.assertEqual(p.returncode,2,p.stderr)
            self.assertFalse(json.loads(p.stdout)["contract_valid"])
            self.assertEqual(list(root.iterdir()),[path])

    def test_loaded_snapshot_not_reread_after_producer_changes_file(self):
        with TemporaryDirectory() as td:
            root=Path(td);path=root/"plan.json"
            raw=json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[
                {"path":"a.json","expected_sha256":hashlib.sha256(b"{}").hexdigest()}]}]}).encode()
            path.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            code=("from pathlib import Path;import sys;Path(sys.argv[1]).write_text('{}');"
                  "Path(sys.argv[2],'a.json').write_bytes(b'[]')")
            result=subprocess.run([sys.executable,PROGRAM,"--contract",path,
                     "--require-contract-sha256",pin,"--stage",root/"stage","--",
                     sys.executable,"-c",code,path,"{out}"],capture_output=True,text=True,timeout=20)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertEqual(path.read_text(),"{}")
            receipt=json.loads(result.stdout)
            self.assertEqual(receipt["contract_sha256"],pin)
            self.assertEqual(receipt["retry_candidates"],["a"])
