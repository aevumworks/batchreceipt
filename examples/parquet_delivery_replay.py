"""One synthetic Parquet delivery: structural, exact-value and byte-custody gates."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from parquet_decimal_receipt import review as decimals
from parquet_text_receipt import review as text

ROOT=Path(__file__).resolve().parents[1]
VALUES=["9007199254740993.0000","123456789012345.6789","0.0001","1.2000"]
TEXT=[None,"",None,"NULL"]
CSV=b'id,note\n001,\n002,""\n003,NULL\n004,"NULL"\n'
FILES=("report.parquet","guide.txt")


def produce(stage,mode):
    import pyarrow as pa
    import pyarrow.csv as pc
    import pyarrow.compute as compute
    import pyarrow.parquet as pq
    table=pc.read_csv(pa.BufferReader(CSV),convert_options=pc.ConvertOptions(
        column_types={"id":pa.string(),"note":pa.string()},null_values=["","NULL"],
        strings_can_be_null=True,quoted_strings_can_be_null=mode=="bad-null"))
    t=pa.decimal128(25,4)
    values=([float(v) for v in VALUES] if mode=="bad-decimal" else [Decimal(v) for v in VALUES])
    amounts=compute.cast(pa.array(values),t,safe=False) if mode=="bad-decimal" else pa.array(values,type=t)
    pq.write_table(table.append_column("amount",amounts),stage/"report.parquet")
    (stage/"guide.txt").write_text("Fictional report guide",encoding="utf-8")


def run(*args,cwd=None,expected=0):
    proc=subprocess.run([str(x) for x in args],cwd=cwd,capture_output=True,text=True)
    if proc.returncode!=expected:
        raise RuntimeError(f"Unexpected exit {proc.returncode}: {proc.stderr}")
    return proc.stdout


def replay(pack):
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        numbers=root/"approved.csv";notes=root/"approved.json"
        ids=[f"{i+1:03d}" for i in range(len(VALUES))]
        numbers.write_text("id,amount\n"+"".join(f"{k},{v}\n" for k,v in zip(ids,VALUES)),encoding="utf-8")
        notes.write_text(json.dumps([{"id":k,"note":v} for k,v in zip(ids,TEXT)]),encoding="utf-8")
        contract=root/"contract.json"
        contract.write_text(json.dumps({"version":1,"inputs":[{"id":"report",
            "artifacts":[{"path":f,"kind":"nonempty"} for f in FILES]}]}),encoding="utf-8")
        def semantic(folder):
            file=folder/"report.parquet"
            return (decimals(numbers,file,key="id",expected_column="amount",decimal_column="amount",
                             precision=25,scale=4)["matched"],
                    text(notes,file,key="id",field="note")["matched"])
        stages={}
        for mode in ("good","bad-null","bad-decimal"):
            stage=root/mode
            result=json.loads(run(sys.executable,ROOT/"batchreceipt.py","--contract",contract,"--stage",stage,
                "--",sys.executable,Path(__file__).resolve(),"--produce",mode,"--output","{out}"))
            if result["producer_exit"]!=0:
                raise RuntimeError("Producer failed")
            stages[mode]=stage
        cases=[("complete","good","good",True,(True,True),0),
               ("bad-null-before-snapshot","bad-null","bad-null",True,(True,False),0),
               ("bad-decimal-before-snapshot","bad-decimal","bad-decimal",True,(False,True),0),
               ("guide-omitted","good","good",False,(True,True),1),
               ("report-replaced","good","bad-decimal",True,(False,True),1)]
        results={}
        for name,baseline,delivered,guide,expected_values,expected_pack in cases:
            manifest=root/(name+".manifest.json")
            received=root/(name+".received");received.mkdir()
            # Snapshotting failing production here is a deliberate negative control.
            run(sys.executable,"-m","packreceipt","scan",stages[baseline],"--out",manifest,cwd=pack)
            shutil.copyfile(stages[delivered]/"report.parquet",received/"report.parquet")
            if guide:
                shutil.copyfile(stages[baseline]/"guide.txt",received/"guide.txt")
            report=root/(name+".json")
            run(sys.executable,"-m","packreceipt","verify",manifest,received,"--html",root/(name+".html"),
                "--json",report,cwd=pack,expected=expected_pack)
            values=semantic(received)
            if values!=expected_values:
                raise RuntimeError("Unexpected semantic receipt")
            results[name]={"producer_structural_exit":0,"producer_value_checks":semantic(stages[baseline]),
                "received_decimal_match":values[0],"received_nullable_text_match":values[1],
                "pack_exit":expected_pack,"pack_counts":json.loads(report.read_text(encoding="utf-8"))["counts"]}
        return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packreceipt-root",type=Path)
    p.add_argument("--produce",choices=("good","bad-null","bad-decimal"))
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    if a.produce is not None:
        if a.output is None:p.error("producer requires output")
        produce(a.output,a.produce)
    elif a.packreceipt_root is not None:
        print(json.dumps(replay(a.packreceipt_root.resolve()),indent=2))
    else:
        p.error("pass --packreceipt-root")
