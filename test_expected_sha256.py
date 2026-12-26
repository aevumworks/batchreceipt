import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import inspect_artifact,validate_contract,ContractError

PROGRAM=Path(__file__).resolve().with_name("batchreceipt.py")


class ExpectedDigestTests(unittest.TestCase):
    def test_equal_size_binary_swap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            expected={"a":b"\x00abc\xff","b":b"\x00xyz\xff"}
            spec={"version":1,"inputs":[{"id":n,"artifacts":[{"path":n+".bin","kind":"file"}]}
                                       for n in expected]}
            plan=root/"plan.json"
            for name,digest,swapped,want in (("legacy",False,True,0),("bad",True,True,1),
                                             ("good",True,False,0)):
                for row in spec["inputs"]:
                    if digest:
                        row["artifacts"][0]["expected_sha256"]=hashlib.sha256(expected[row["id"]]).hexdigest()
                plan.write_text(json.dumps(spec))
                a,b=(expected["b"],expected["a"]) if swapped else (expected["a"],expected["b"])
                code=f"from pathlib import Path;import sys;p=Path(sys.argv[1]);(p/'a.bin').write_bytes({a!r});(p/'b.bin').write_bytes({b!r})"
                p=subprocess.run([sys.executable,PROGRAM,"--contract",plan,"--stage",root/name,
                                  "--exact-stage","--",sys.executable,"-c",code,"{out}"],
                                 capture_output=True,text=True,timeout=20)
                self.assertEqual(p.returncode,want,p.stderr)
                report=json.loads(p.stdout)
                self.assertEqual(report["producer_exit"],0)
                self.assertEqual(report["stage_inventory"]["missing_files"],[])
                self.assertEqual(report["stage_inventory"]["unexpected_files"],[])
                self.assertEqual(report["retry_candidates"],["a","b"] if want else [])
                for row in report["inputs"]:
                    artifact=row["artifacts"][0]
                    self.assertEqual(artifact["bytes"],5)
                    self.assertEqual(artifact["status"],"wrong_digest" if want else "ok")
                    if digest:self.assertEqual(artifact["sha256_matches"],not want)
                    else:self.assertNotIn("sha256_matches",artifact)

    def test_kind_checks_precede_digest_and_empty_file_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            p=root/"a.csv";p.write_bytes(b"id\nA\n")
            art={"path":"a.csv","kind":"csv","columns":["id"],"expected_rows":1,
                 "expected_sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
            self.assertEqual(inspect_artifact(root,art,"a")[0],"ok")
            art["expected_sha256"]="0"*64
            self.assertEqual(inspect_artifact(root,art,"a")[0],"wrong_digest")
            art["expected_rows"]=2
            self.assertNotIn(inspect_artifact(root,art,"a")[0],("ok","wrong_digest"))
            p.write_bytes(b"")
            self.assertEqual(inspect_artifact(root,{"path":"a.csv","expected_sha256":hashlib.sha256(b"").hexdigest()},"a"),
                             ("ok",0))

    def test_malformed_hash_refused(self):
        for bad in ("","a"*63,"A"*64,"g"*64,None,True):
            with self.subTest(bad=bad),self.assertRaises(ContractError):
                validate_contract({"version":1,"inputs":[{"id":"a","artifacts":[
                    {"path":"a","expected_sha256":bad}]}]})
