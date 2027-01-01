"""Ordered CSV record identities through the real batch and recovery selection."""
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import (ContractError, contract_from_csv, inspect_artifact,
                          inspect_csv_stream, validate_contract)
from scripts.build_zipapp import build


class CSVRosterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.art = {"path": "out.csv", "kind": "csv", "columns": ["id", "value"],
                    "csv_identity_column": "id", "expected_csv_ids": ["001", "002", "003"]}

    def plan(self, art):
        return {"version": 1, "inputs": [{"id": "batch", "artifacts": [art]}]}

    def test_contract_and_compiler(self):
        validate_contract(self.plan(self.art))
        for patch in ({"kind": "jsonl"}, {"csv_identity_column": ""},
                      {"csv_identity_column": "other"}, {"expected_csv_ids": ["001", "001"]},
                      {"expected_csv_ids": [1]}, {"expected_csv_ids": [""]},
                      {"expected_csv_ids": ["\ud800"]}, {"expected_rows": 2}):
            with self.subTest(patch=patch), self.assertRaises(ContractError):
                validate_contract(self.plan({**self.art, **patch}))
        for k in ("csv_identity_column", "expected_csv_ids"):
            with self.assertRaises(ContractError):
                validate_contract(self.plan({key:v for key,v in self.art.items() if key != k}))
        file = self.root / "contract.csv"
        with file.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["input_id","path","kind","columns_json","csv_identity_column","expected_csv_ids_json"])
            writer.writerow(["batch","out.csv","csv",json.dumps(self.art["columns"]),
                             "id",json.dumps(self.art["expected_csv_ids"])])
        self.assertEqual(contract_from_csv(file), self.plan(self.art))

    def test_ordered_oracle(self):
        values = ["001","002","003","01","", "中文"]
        for seq in itertools.product(values, repeat=3):
            src = io.StringIO(newline="")
            writer = csv.writer(src)
            writer.writerow(["id","value"])
            writer.writerows((ident, "line\nnext") for ident in seq)
            src.seek(0)
            self.assertEqual(inspect_csv_stream(src,self.art),
                             "ok" if list(seq)==self.art["expected_csv_ids"] else "wrong_csv_ids")
        for text,status in [("id,value\n001,one\n","wrong_csv_ids"),
                            ("id,value\n001,one\n002,two\n003,three\n004,four\n","wrong_csv_ids"),
                            ("id,value\n001,one\n002,two\n003,three\n\"bad","invalid_csv")]:
            self.assertEqual(inspect_csv_stream(io.StringIO(text),self.art),status)
        self.assertEqual(inspect_csv_stream(io.StringIO("id,value\n"),
                         {**self.art,"expected_csv_ids":[]}),"ok")
        self.assertEqual(inspect_csv_stream(io.StringIO("other,value\n"),
                         {k:v for k,v in self.art.items() if k!="columns"}),"wrong_header")

    def test_literal_unicode_nullable_and_digest(self):
        path=self.root/"out.csv"
        art = {**self.art,"expected_csv_ids":["é","e\u0301","中文"],
               "expected_null_counts":{"value":1}}
        path.write_bytes('"id","value"\r\n"é",""\r\n"é",\r\n"中文","line\nnext"\r\n'.encode())
        pin=hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(inspect_artifact(self.root,{**art,"expected_sha256":pin},"batch")[0],"ok")
        self.assertEqual(inspect_artifact(self.root,{**art,"expected_csv_ids":["e\u0301","é","中文"]},"batch")[0],"wrong_csv_ids")
        self.assertEqual(inspect_artifact(self.root,{**art,"expected_sha256":"0"*64},"batch")[0],"wrong_digest")

    def test_native_sqlite_export_and_recovery(self):
        # Real SQL rows, same count, different ordered membership.
        app=self.root/"batchreceipt.pyz"
        app.write_bytes(build(Path(__file__).resolve().parent))
        plan={"version":1,"inputs":[{"id":n,"artifacts":[{**self.art,"path":n+".csv","expected_rows":3}]}
                                     for n in ("correct","duplicate","reordered")]}
        original=self.root/"plan.json"; original.write_text(json.dumps(plan))
        pin=hashlib.sha256(original.read_bytes()).hexdigest()
        producer=self.root/"producer.py"
        producer.write_text("""import csv,sqlite3,sys
from pathlib import Path
d=sqlite3.connect(':memory:')
d.executescript("CREATE TABLE requested(id TEXT); INSERT INTO requested VALUES ('001'),('002'),('003'); CREATE TABLE answers(id TEXT,value TEXT); INSERT INTO answers VALUES ('001','one'),('002','two'),('003','three');")
def emit(name,order):
    with (Path(sys.argv[1])/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['id','value'])
        w.writerows(d.execute('SELECT requested.id,answers.value FROM requested JOIN answers USING(id) ORDER BY requested.id '+order))
emit('correct','ASC');emit('reordered','DESC')
d.executescript("DELETE FROM answers WHERE id='002'; INSERT INTO answers VALUES ('001','other');")
emit('duplicate','ASC')
""")
        p=subprocess.run([sys.executable,str(app),"--contract",str(original),"--require-contract-sha256",pin,
                           "--stage",str(self.root/"stage"),"--exact-stage","--",sys.executable,str(producer),"{out}"],
                         capture_output=True,text=True,timeout=20)
        self.assertEqual(p.returncode,1,p.stderr)
        rec=json.loads(p.stdout)
        self.assertEqual(rec["producer_exit"],0)
        self.assertEqual(rec["retry_candidates"],["duplicate","reordered"])
        for row in rec["inputs"]:
            self.assertEqual(row["artifacts"][0]["status"],"ok" if row["id"]=="correct" else "wrong_csv_ids")
            self.assertEqual(inspect_artifact(self.root/"stage",{"path":row["id"]+".csv","kind":"csv","expected_rows":3},"")[0],"ok")
        receipt=self.root/"receipt.json"; receipt.write_text(p.stdout)
        target=self.root/"selected.json"
        p=subprocess.run([sys.executable,str(app),"--select-retry-contract","--contract",str(original),
                           "--require-contract-sha256",pin,"--receipt",str(receipt),"--out",str(target)],
                          capture_output=True,text=True,timeout=20)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        self.assertEqual(json.loads(target.read_text())["inputs"],plan["inputs"][1:])
        self.assertFalse(json.loads(p.stdout)["producer_executed"])

if __name__=="__main__":
    unittest.main()
