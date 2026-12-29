"""Compile an independently pinned CSV of workbook cell intent into a review plan."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re

from batchreceipt import valid_sha256,ContractError
from examples.xlsx_batch_review import validate,MAX_PLAN,ordinary

HEADER=["id","file","cell","kind","value","formula"]


def compile_plan(raw,pin,template_pin,sheet,checks,policy_cells,names=None):
    if (not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_PLAN
        or not valid_sha256(pin) or hashlib.sha256(raw).hexdigest()!=pin):
        raise ValueError("pinned CSV unavailable")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    if next(reader,None)!=HEADER:
        raise ValueError("expected exact job/cell CSV columns")
    jobs={}
    for i,row in enumerate(reader):
        if i>=128*128 or len(row)!=len(HEADER):
            raise ValueError("bounded complete cell rows required")
        ident,file,cell,kind,value,formula=row
        if kind not in ("literal","literal-text","formula"):
            raise ValueError("explicit cell kind required")
        if kind!="formula" and formula!="":
            raise ValueError("formula only belongs to formula rows")
        if kind!="literal-text":
            if not re.fullmatch(r"-?(?:0|[1-9][0-9]{0,15})",value):
                raise ValueError("expected exact decimal safe integer")
            value=int(value)
        if ident in jobs and jobs[ident]["file"]!=file:
            raise ValueError("job filename changed within CSV")
        job=jobs.setdefault(ident,{"id":ident,"file":file,"cells":[]})
        item={"sheet":sheet,"cell":cell,"kind":kind,"value":value}
        if kind=="formula":item["formula"]=formula
        job["cells"].append(item)
    result={"schema":"batchreceipt.xlsx-batch-review.v1","template_sha256":template_pin,
            "sheet":sheet,"checks":checks,"policy_cells":policy_cells,"jobs":list(jobs.values())}
    if names is not None:result["names"]=names
    validate(result)
    data=(json.dumps(result,sort_keys=True,ensure_ascii=True,indent=2)+"\n").encode("ascii")
    if len(data)>MAX_PLAN:raise ValueError("compiled plan exceeds byte budget")
    return data


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",type=Path);p.add_argument("--require-csv-sha256",required=True)
    p.add_argument("--template-sha256",required=True);p.add_argument("--sheet",required=True)
    p.add_argument("--check",action="append",required=True)
    p.add_argument("--policy-cell",action="append",default=[])
    p.add_argument("--name",action="append",default=None)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args(argv)
    try:
        ordinary(a.csv)
        with a.csv.open("rb") as f:raw=f.read(MAX_PLAN+1)
        data=compile_plan(raw,a.require_csv_sha256,a.template_sha256,a.sheet,a.check,a.policy_cell,a.name)
        with a.output.open("xb") as f:f.write(data)
    except (OSError,ValueError,TypeError,ContractError,csv.Error,RecursionError):
        p.exit(2,"workbook plan compilation unavailable; use a new output file\n")
    print(json.dumps({"csv_sha256":a.require_csv_sha256,"plan_sha256":hashlib.sha256(data).hexdigest(),
                      "template_sha256":a.template_sha256},sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
