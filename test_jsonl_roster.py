"""Exact unordered record-roster acceptance in ordinary and pinned core CLI."""
import csv
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import (
    ContractError, contract_from_csv, inspect_artifact,
    validate_contract,
)
from scripts.build_zipapp import build


class JSONLRosterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = Path(__file__).resolve().parent
        self.art = {"path": "records.jsonl", "kind": "jsonl",
                    "jsonl_identity_key": "custom_id",
                    "expected_jsonl_ids": ["001", "002", "003"]}

    def plan(self, art):
        return {"version": 1, "inputs": [{"id": "batch", "artifacts": [art]}]}

    def test_contract_and_csv_compiler(self):
        for patch in ({"kind": "json"}, {"jsonl_identity_key": None},
                      {"expected_jsonl_ids": ["001", "001"]},
                      {"expected_jsonl_ids": [""]},
                      {"expected_jsonl_ids": [1]},
                      {"expected_jsonl_ids": ["\ud800"]},
                      {"expected_rows": 2}):
            with self.subTest(patch=patch), self.assertRaises(ContractError):
                validate_contract(self.plan({**self.art, **patch}))
        for missing in ("jsonl_identity_key", "expected_jsonl_ids"):
            with self.assertRaises(ContractError):
                validate_contract(self.plan({k:v for k,v in self.art.items() if k != missing}))
        table = self.root / "contract.csv"
        with table.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["input_id","path","kind","jsonl_identity_key","expected_jsonl_ids_json"])
            writer.writerow(["batch",self.art["path"],"jsonl","custom_id",json.dumps(self.art["expected_jsonl_ids"])])
        self.assertEqual(contract_from_csv(table), self.plan(self.art))

    def test_exhaustive_ordered_sequences_and_wrong_types(self):
        values = ["001","002","003","01",1,None,True,["001"],{}]
        file = self.root / self.art["path"]
        for sequence in itertools.product(values, repeat=3):
            file.write_text("".join(json.dumps({"custom_id":v})+"\n" for v in sequence),encoding="utf-8")
            expected = "ok" if all(isinstance(x,str) for x in sequence) and sorted(sequence) == ["001","002","003"] else "wrong_jsonl_ids"
            with self.subTest(sequence=sequence):
                self.assertEqual(inspect_artifact(self.root,self.art,"batch")[0],expected)
        for data,status in [(b'', "wrong_jsonl_ids"),(b'{}\n',"wrong_jsonl_ids"),
                            (b'null\n',"wrong_jsonl_ids"),(b'{"custom_id":"001"}\n',"wrong_jsonl_ids"),
                            (b'{"custom_id":"unknown"}\n{"incomplete":',"invalid_jsonl"),
                            (b'{"custom_id":"001","custom_id":"002"}\n',"invalid_jsonl")]:
            file.write_bytes(data)
            self.assertEqual(inspect_artifact(self.root,self.art,"batch")[0],status)
        file.write_bytes(b'')
        self.assertEqual(inspect_artifact(self.root,{**self.art,"expected_jsonl_ids":[]},"batch")[0],"ok")

    def test_unicode_identity_is_exact(self):
        file = self.root / self.art["path"]
        art = {**self.art, "expected_jsonl_ids":["é","e\u0301","中文","001"]}
        file.write_text("".join(json.dumps({"custom_id":x})+"\n" for x in reversed(art["expected_jsonl_ids"])),encoding="utf-8")
        self.assertEqual(inspect_artifact(self.root,art,"batch")[0],"ok")
        file.write_text(file.read_text().replace("e\\u0301","\\u00e9"),encoding="utf-8")
        self.assertEqual(inspect_artifact(self.root,art,"batch")[0],"wrong_jsonl_ids")

    def test_native_sqlite_join_and_pinned_zipapp_selection(self):
        app = self.root / "batchreceipt.pyz"
        app.write_bytes(build(self.source))
        plan = {"version":1,"inputs":[
            {"id":name,"artifacts":[{**self.art,"path":name+".jsonl"}]}
            for name in ("correct","duplicate")]}
        original = self.root / "plan.json"
        original.write_text(json.dumps(plan),encoding="utf-8")
        pin = hashlib.sha256(original.read_bytes()).hexdigest()
        producer = self.root / "producer.py"
        producer.write_text("""import sqlite3,json,sys
from pathlib import Path
db=sqlite3.connect(':memory:')
db.executescript("CREATE TABLE requested(id TEXT); INSERT INTO requested VALUES ('001'),('002'),('003'); CREATE TABLE answers(id TEXT,value TEXT); INSERT INTO answers VALUES ('001','good'),('002','good'),('003','good');")
out=Path(sys.argv[1])
def export(name):
    rows=db.execute('SELECT requested.id, answers.value FROM requested JOIN answers USING(id) ORDER BY requested.id DESC, answers.value')
    (out/(name+'.jsonl')).write_text(''.join(json.dumps({'custom_id':row[0],'value':row[1]})+'\\n' for row in rows),encoding='utf-8')
export('correct')
db.executescript("DELETE FROM answers WHERE id='002'; INSERT INTO answers VALUES ('001','duplicate');")
export('duplicate')
""",encoding="utf-8")
        proc = subprocess.run([sys.executable,str(app),"--contract",str(original),"--require-contract-sha256",pin,
                               "--stage",str(self.root/"stage"),"--exact-stage","--",sys.executable,str(producer),"{out}"],
                              capture_output=True,text=True,timeout=20)
        self.assertEqual(proc.returncode,1,proc.stderr)
        receipt=json.loads(proc.stdout)
        self.assertEqual(receipt["producer_exit"],0)
        self.assertEqual(receipt["retry_candidates"],["duplicate"])
        self.assertEqual([row["artifacts"][0]["status"] for row in receipt["inputs"]],["ok","wrong_jsonl_ids"])
        for name in ("correct","duplicate"):
            self.assertEqual(inspect_artifact(self.root/"stage",{"path":name+".jsonl","kind":"jsonl","expected_rows":3},name)[0],"ok")
        rec=self.root/"receipt.json"; rec.write_text(proc.stdout,encoding="utf-8")
        target=self.root/"selected.json"
        proc=subprocess.run([sys.executable,str(app),"--select-retry-contract","--contract",str(original),
                             "--require-contract-sha256",pin,"--receipt",str(rec),"--out",str(target)],
                            capture_output=True,text=True,timeout=20)
        self.assertEqual(proc.returncode,0,proc.stdout+proc.stderr)
        self.assertEqual(json.loads(target.read_text())["inputs"],plan["inputs"][1:])
        status=json.loads(proc.stdout)
        self.assertFalse(status["producer_executed"])
        self.assertFalse(status["retry_authorized"])
