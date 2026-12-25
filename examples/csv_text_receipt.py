"""Compare selected exact CSV text fields by independent stable row key."""
import argparse
import csv
import io
import json
from pathlib import Path

MAX_BYTES=4*1024*1024
MAX_RECORDS=100_000


def read_rows(path,key,fields):
    if not fields or len(set(fields))!=len(fields) or key in fields:
        raise ValueError("need distinct non-key fields")
    with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("CSV exceeds byte budget")
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    names=next(reader,None)
    if (not names or any(not n.strip() for n in names) or len(set(names))!=len(names)
            or not {key,*fields}<=set(names)):
        raise ValueError("expected distinct nonblank headers and selected fields")
    ki=names.index(key);indices=[names.index(name) for name in fields]
    result={}
    for i,row in enumerate(reader,1):
        if i>MAX_RECORDS:raise ValueError("record limit exceeded")
        if len(row)!=len(names):raise ValueError("record width differs")
        k=row[ki]
        if not k.strip() or k in result:raise ValueError("blank or duplicate key")
        result[k]=(i,tuple(row[j] for j in indices))
    return result


def audit(before,after,fields):
    differences=[]
    for k,(i,vals) in before.items():
        if k not in after:
            differences.append({"source_record":i,"status":"missing_row"})
            continue
        j,new=after[k]
        changed=[name for name,a,b in zip(fields,vals,new) if a!=b]
        if changed:
            differences.append({"source_record":i,"output_record":j,"status":"changed_text","fields":changed})
    differences.extend({"output_record":j,"status":"unexpected_row"} for k,(j,_) in after.items() if k not in before)
    return {"matched":not differences,"source_records":len(before),"output_records":len(after),
            "review_records":len(differences),"differences":differences}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("output",type=Path)
    p.add_argument("--key",required=True);p.add_argument("--field",action="append",required=True)
    a=p.parse_args(argv)
    try:
        report=audit(read_rows(a.source,a.key,a.field),read_rows(a.output,a.key,a.field),a.field)
    except (OSError,ValueError,csv.Error) as exc:p.exit(2,f"Cannot compare: {type(exc).__name__}\n")
    print(json.dumps(report,indent=2,ensure_ascii=True))
    return 0 if report["matched"] else 1


if __name__=="__main__":
    raise SystemExit(main())
