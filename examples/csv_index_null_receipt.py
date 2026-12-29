"""Explicit leading CSV index and per-column literal null policy, no inference."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

MAX_BYTES=8*1024*1024
MAX_ROWS=100000
MAX_COLUMNS=256


def schema(plan):
    if type(plan) is not dict or set(plan)!={"index_name","columns","null_values"}:
        raise ValueError("explicit CSV plan required")
    index=plan["index_name"]
    cols=plan["columns"]
    nulls=plan["null_values"]
    if (type(index) is not str or not index or type(cols) is not list or not 1<=len(cols)<=MAX_COLUMNS
        or any(type(c) is not str or not c for c in cols) or len(set(cols))!=len(cols) or index in cols
        or type(nulls) is not dict or not set(nulls)<=set(cols)):
        raise ValueError("unsupported index and column plan")
    for markers in nulls.values():
        if type(markers) is not list or any(type(m) is not str for m in markers) or len(set(markers))!=len(markers):
            raise ValueError("literal per-column null markers required")
    return index,cols,nulls


def records(raw,plan,pin):
    if len(raw)>MAX_BYTES or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("approved source digest or size")
    index,cols,_=schema(plan)
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    header=next(reader,None)
    if header!=cols:
        raise ValueError("approved data header does not match")
    rows=[]
    seen=set()
    for row in reader:
        if len(rows)>=MAX_ROWS or len(row)!=len(cols)+1 or not row[0] or row[0] in seen:
            raise ValueError("row width, identity or budget")
        seen.add(row[0])
        rows.append(row)
    return index,cols,rows


def expected(raw,plan,pin):
    _,cols,rows=records(raw,plan,pin)
    markers={c:set(plan["null_values"].get(c,[])) for c in cols}
    return {"columns":cols,"index":[r[0] for r in rows],
            "values":[[None if v in markers[c] else v for c,v in zip(cols,r[1:])] for r in rows]}


def normalize_header(raw,plan,pin):
    index,cols,rows=records(raw,plan,pin)
    stream=io.StringIO(newline="")
    writer=csv.writer(stream,lineterminator="\r\n")
    writer.writerow([index,*cols]);writer.writerows(rows)
    normalized=stream.getvalue().encode("utf-8")
    if len(normalized)>MAX_BYTES:
        raise ValueError("normalized byte budget")
    check=list(csv.reader(io.StringIO(normalized.decode("utf8"),newline=""),strict=True))
    if check!=[[index,*cols],*rows]:
        raise ValueError("normalized record mismatch")
    return normalized


def review(raw,plan,pin,observed):
    a=expected(raw,plan,pin)
    if type(observed) is not dict or set(observed)!={"columns","index","values"}:
        raise ValueError("observed literal table required")
    cols,ids,rows=(observed[k] for k in ("columns","index","values"))
    if (type(cols) is not list or any(type(v) is not str for v in cols) or
        type(ids) is not list or any(v is not None and type(v) is not str for v in ids) or
        type(rows) is not list or len(rows)>MAX_ROWS or
        any(type(r) is not list or any(v is not None and type(v) is not str for v in r) for r in rows)):
        raise ValueError("observed columns, IDs and cells must be literal text/null")
    col_match=cols==a["columns"]
    id_match=ids==a["index"]
    cell_match=rows==a["values"]
    id_diffs=sum(x!=y for x,y in zip(ids,a["index"]))+abs(len(ids)-len(a["index"]))
    cell_diffs=sum(x!=y for x,y in zip(rows,a["values"]))+abs(len(rows)-len(a["values"]))
    return {"matched":col_match and id_match and cell_match,
            "columns_matched":col_match,"index_matched":id_match,"values_matched":cell_match,
            "index_differences":id_diffs,"different_value_rows":cell_diffs,
            "expected_rows":len(a["values"]),"observed_rows":len(rows),"approved_sha256":pin}


def parse_json(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique)


def read(path):
    with path.open("rb") as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("input byte budget")
    return raw


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("plan",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-source-sha256",required=True)
    p.add_argument("--require-plan-sha256",required=True)
    args=p.parse_args()
    try:
        raw_plan=read(args.plan)
        if hashlib.sha256(raw_plan).hexdigest()!=args.require_plan_sha256:
            raise ValueError("approved plan digest")
        raw_observed=read(args.observed)
        result=review(read(args.source),parse_json(raw_plan),args.require_source_sha256,parse_json(raw_observed))
        result["plan_sha256"]=args.require_plan_sha256
        result["observed_sha256"]=hashlib.sha256(raw_observed).hexdigest()
    except (ValueError,TypeError,OSError,UnicodeError,csv.Error,RecursionError):
        p.exit(2,"CSV index evidence unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])


if __name__=="__main__":
    raise SystemExit(main())
