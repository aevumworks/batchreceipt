import csv
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from csv_text_receipt import read_rows,audit

ROOT=Path(__file__).resolve().parents[1]
RAW='id,note,status\r\n001,"你好\r\nworld",\r\n002,"a,b",ok\r\n'.encode()


def replay(core=None):
    """Run structure check and exact-content check on actual parser/writer output."""
    core=Path(core or ROOT/"batchreceipt.py")
    with TemporaryDirectory() as t:
        p=Path(t);source=p/"approved.csv";source.write_bytes(RAW)
        producer=p/"producer.py"
        producer.write_text(
          "import csv,sys\nfrom pathlib import Path\n"
          "for label,newline in [('preserve',''),('normalize',None)]:\n"
          " with open(sys.argv[1],encoding='utf-8',newline=newline) as f: rows=list(csv.reader(f,strict=True))\n"
          " with (Path(sys.argv[2])/(label+'.csv')).open('w',encoding='utf-8',newline='') as f: csv.writer(f).writerows(rows)\n",
          encoding="utf-8")
        contract=p/"contract.json"
        contract.write_text(json.dumps({"version":1,"inputs":[
            {"id":name,"artifacts":[{"path":name+".csv","kind":"csv","columns":["id","note","status"],"expected_rows":2}]}
            for name in ("preserve","normalize")]}))
        stage=p/"stage"
        proc=subprocess.run([sys.executable,str(core),"--contract",str(contract),"--stage",str(stage),
              "--",sys.executable,str(producer),str(source),"{out}"],capture_output=True,text=True)
        if proc.returncode!=0:raise AssertionError(proc.stderr)
        structural=json.loads(proc.stdout)
        expected=read_rows(source,"id",["note","status"])
        semantic={name:audit(expected,read_rows(stage/(name+".csv"),"id",["note","status"]),["note","status"])
                  for name in ("preserve","normalize")}
        return {"structural_exit":proc.returncode,"producer_exit":structural["producer_exit"],
                "structural_statuses":[r["artifacts"][0]["status"] for r in structural["inputs"]],
                "text_receipts":semantic,"approved_unchanged":source.read_bytes()==RAW}


class CSVTextReceipt(unittest.TestCase):
    def test_real_csv_normalizing_roundtrip(self):
        r=replay()
        self.assertEqual(r["producer_exit"],0)
        self.assertEqual(r["structural_statuses"],["ok","ok"])
        self.assertTrue(r["text_receipts"]["preserve"]["matched"])
        self.assertEqual(r["text_receipts"]["normalize"]["differences"],
            [{"source_record":1,"output_record":1,"status":"changed_text","fields":["note"]}])
        self.assertTrue(r["approved_unchanged"])

    def test_row_order_and_blank_values(self):
        with TemporaryDirectory() as t:
            p=Path(t);src=p/"a.csv";dst=p/"b.csv"
            src.write_text("id,note,flag\n1,,x\n2,y,\n")
            dst.write_text("flag,note,id\n,y,2\nx,,1\n")
            a=read_rows(src,"id",["note","flag"]);b=read_rows(dst,"id",["note","flag"])
            self.assertTrue(audit(a,b,["note","flag"])["matched"])
            dst.write_text("id,note,flag\n3,y,\n")
            r=audit(a,read_rows(dst,"id",["note","flag"]),["note","flag"])
            self.assertEqual(r["review_records"],3)
            dst.write_text("id,note,flag\n1,,x\n1,y,\n")
            with self.assertRaises(ValueError):read_rows(dst,"id",["note","flag"])
