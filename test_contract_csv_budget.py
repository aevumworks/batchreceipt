"""Large machine-generated roster columns need an explicit compile-time budget."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
import io

from batchreceipt import contract_main
from scripts.build_zipapp import build


class ContractCSVBudgetTests(unittest.TestCase):
    def test_exact_boundary_and_scoped_restoration(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            table=root/"table.csv"; out=root/"contract.json"
            roster=json.dumps(["x"*1000])
            with table.open("w",encoding="utf8",newline="") as stream:
                writer=csv.writer(stream)
                writer.writerow(["input_id","path","kind","jsonl_identity_key","expected_jsonl_ids_json"])
                writer.writerow(["batch","output.jsonl","jsonl","id",roster])
            previous=csv.field_size_limit()
            with redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO()):
                for budget in (len(roster)-1,0,4194305):
                    with self.assertRaises(SystemExit) as error:
                        contract_main([str(table),"--out",str(out),"--csv-field-limit",str(budget)])
                    self.assertEqual(error.exception.code,2)
                    self.assertFalse(out.exists())
                    self.assertEqual(csv.field_size_limit(),previous)
                self.assertEqual(contract_main([str(table),"--out",str(out),"--csv-field-limit",str(len(roster))]),0)
                original=out.read_bytes()
                self.assertEqual(csv.field_size_limit(),previous)
                with self.assertRaises(SystemExit):
                    contract_main([str(table),"--out",str(out),"--csv-field-limit",str(len(roster))])
                self.assertEqual(csv.field_size_limit(),previous)
                self.assertEqual(out.read_bytes(),original)

    def test_fifty_thousand_approved_ids_read_only_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            table=root/"roster.csv"; out=root/"approved.json"; app=root/"batchreceipt.pyz"
            app.write_bytes(build(Path(__file__).resolve().parent))
            ids=[f"REQ-{i:05d}" for i in range(50000)]
            roster=json.dumps(ids,separators=(",",":"))
            self.assertEqual(len(roster),600001)
            with table.open("w",encoding="utf8",newline="") as stream:
                writer=csv.writer(stream)
                writer.writerow(["input_id","path","kind","jsonl_identity_key","expected_jsonl_ids_json"])
                writer.writerow(["batch","results.jsonl","jsonl","custom_id",roster])
            original=table.read_bytes()
            def invoke(*args):
                return subprocess.run([sys.executable,str(app),*map(str,args)],capture_output=True,text=True,timeout=40)
            bad=invoke("--compile-contract",table,"--out",out)
            self.assertEqual(bad.returncode,2,bad.stderr)
            self.assertFalse(out.exists())
            good=invoke("--compile-contract",table,"--out",out,"--csv-field-limit",len(roster))
            self.assertEqual(good.returncode,0,good.stderr)
            self.assertEqual(table.read_bytes(),original)
            approved=out.read_bytes()
            self.assertEqual(json.loads(approved)["inputs"][0]["artifacts"][0]["expected_jsonl_ids"],ids)
            pin=hashlib.sha256(approved).hexdigest()
            for label,observations in (("exact",list(reversed(ids))),
                                       ("duplicate",ids[:-1]+[ids[0]])):
                stage=root/label; stage.mkdir()
                file=stage/"results.jsonl"
                with file.open("w",encoding="utf8",newline="\n") as stream:
                    for ident in observations:
                        stream.write(json.dumps({"custom_id":ident},separators=(",",":"))+"\n")
                before=hashlib.sha256(file.read_bytes()).hexdigest()
                proc=invoke("--verify-stage","--contract",out,"--stage",stage,
                            "--require-contract-sha256",pin,"--require-distinct-files")
                self.assertEqual(proc.returncode,0 if label=="exact" else 1,proc.stdout+proc.stderr)
                report=json.loads(proc.stdout)
                self.assertFalse(report["producer_executed"])
                self.assertEqual(report["artifacts_match"],label=="exact")
                self.assertEqual(report["inputs"][0]["artifacts"][0]["status"],
                                 "ok" if label=="exact" else "wrong_jsonl_ids")
                self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(),before)
                self.assertEqual(out.read_bytes(),approved)
