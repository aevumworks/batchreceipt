"""Demonstrate equal-row-count SQL export with incorrect literal ID associations."""
import argparse
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
POLICIES=("BINARY","NOCASE","RTRIM")
IDS=("Ab","aB","AB","ab","part","part ","part  ","Ä","ä","é","e\u0301","１２","12"," x","x","x\t")
HEADER=("row_id","identifier","payload")


def write_rows(path, rows):
    with path.open("x",encoding="utf-8",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(HEADER)
        writer.writerows(rows)


def authored_rows():
    return [(f"row-{i+1:02}",ident,f"payload-{i+1:02}") for i,ident in enumerate(IDS)]


def produce(out):
    con=sqlite3.connect(":memory:")
    try:
        con.executescript("CREATE TABLE lhs(ord INTEGER PRIMARY KEY, row_id TEXT, identifier TEXT);"
                          "CREATE TABLE rhs(ord INTEGER PRIMARY KEY, identifier TEXT, payload TEXT)")
        for i,(row_id,ident,payload) in enumerate(authored_rows()):
            con.execute("INSERT INTO lhs VALUES(?,?,?)",(i,row_id,ident))
            con.execute("INSERT INTO rhs VALUES(?,?,?)",(i,ident,payload))
        for policy in POLICIES:
            # The scalar lookup deliberately chooses one row, hiding
            # the cardinality expansion from a conventional count check.
            # ORDER BY makes the illustrative wrong choice deterministic.
            sql=("SELECT lhs.row_id, lhs.identifier, "
                 "(SELECT rhs.payload FROM rhs WHERE lhs.identifier COLLATE "+policy+
                 " = rhs.identifier ORDER BY rhs.ord LIMIT 1) "
                 "FROM lhs ORDER BY lhs.ord")
            rows=con.execute(sql).fetchall()
            if any(r[2] is None for r in rows):
                raise RuntimeError("fixture lookup failed")
            write_rows(out/(policy+".csv"),rows)
    finally:
        con.close()


def replay():
    with TemporaryDirectory(prefix="batchreceipt-collation-") as td:
        root=Path(td).resolve()
        approved=root/"approved.csv"
        write_rows(approved,authored_rows())
        approved_bytes=approved.read_bytes()
        contract=root/"contract.json"
        contract.write_text(json.dumps({"version":1,"inputs":[
            {"id":p,"artifacts":[{"path":p+".csv","kind":"csv","columns":list(HEADER),
                                     "expected_rows":len(IDS)}]} for p in POLICIES]}),encoding="utf-8")
        stage=root/"stage"
        proc=subprocess.run([sys.executable,"-B",str(ROOT/"batchreceipt.py"),"--contract",str(contract),
            "--stage",str(stage),"--exact-stage","--",sys.executable,"-B",str(Path(__file__).resolve()),
            "--produce","{out}"],capture_output=True,text=True,timeout=30)
        structure=json.loads(proc.stdout)
        if proc.returncode!=0 or not structure["ok"] or structure["producer_exit"]!=0:
            raise RuntimeError("unexpected structural receipt failure")
        result=[]
        for policy,record in zip(POLICIES,structure["inputs"]):
            child=subprocess.run([sys.executable,"-B",str(ROOT/"examples/csv_text_receipt.py"),
                str(approved),str(stage/(policy+".csv")),"--key","row_id","--field","identifier","--field","payload"],
                capture_output=True,text=True,timeout=30)
            received=json.loads(child.stdout)
            result.append({"policy":policy,"structural_status":record["artifacts"][0]["status"],
                           "semantic_exit":child.returncode,"review_records":received["review_records"],
                           "source_records":received["source_records"],"output_records":received["output_records"],
                           "differences":received["differences"]})
        return {"sqlite":sqlite3.sqlite_version,"producer_exit":structure["producer_exit"],
                "structural_exit":proc.returncode,"rows":result,
                "approved_unchanged":approved.read_bytes()==approved_bytes}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--produce",type=Path)
    a=p.parse_args()
    if a.produce:
        produce(a.produce)
    else:
        print(json.dumps(replay(),indent=2))
