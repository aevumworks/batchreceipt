"""Verify created PDF Polygon/PolyLine geometry against an independently pinned JSON plan."""
import argparse
from decimal import Decimal,InvalidOperation
import hashlib
import json
from pathlib import Path
import re
from examples.pdf_annotation_occurrence_receipt import declarations,read_bytes,MAX_PAGES,MAX_ANNOTATIONS

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate plan key")
        d[k]=v
    return d

def coordinates(values,length=None):
    if not isinstance(values,list) or not 1<=len(values)<=4096 or (length is not None and len(values)!=length):
        raise ValueError("coordinate extent")
    if any(type(v) is not str or not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,12})?",v) for v in values):
        raise ValueError("explicit bounded decimal coordinate strings")
    return tuple(Decimal(v) for v in values)

def expected(plan):
    pages=plan["pages"]
    if not isinstance(pages,list) or not 1<=len(pages)<=MAX_PAGES:raise ValueError("page roster")
    result=[];count=0
    for page in pages:
        if not isinstance(page,list):raise ValueError("annotation roster")
        count+=len(page)
        if count>MAX_ANNOTATIONS:raise ValueError("annotation count")
        annotations=[]
        for a in page:
            if not isinstance(a,dict) or set(a)!={"subtype","rect","vertices","flags","intent"}:raise ValueError("explicit annotation fields")
            kind=a["subtype"];flags=a["flags"];intent=a["intent"]
            if kind not in ("/Polygon","/PolyLine") or type(flags) is not int or flags<0 or (intent is not None and (type(intent) is not str or not intent.startswith("/"))):
                raise ValueError("annotation subtype, flags or intent")
            v=coordinates(a["vertices"]);r=coordinates(a["rect"],4)
            if len(v)%2 or len(v)<(6 if kind=="/Polygon" else 4):raise ValueError("ordered coordinate pairs")
            annotations.append((kind,r,flags,(v,intent)))
        result.append(tuple(annotations))
    return result

def review_plan(plan_raw,pdf_raw,pin):
    if type(plan_raw) is not bytes or len(plan_raw)>8*1024*1024 or hashlib.sha256(plan_raw).hexdigest()!=pin:
        raise ValueError("approved plan digest")
    wanted=expected(json.loads(plan_raw,object_pairs_hook=unique))
    actual=declarations(pdf_raw)
    if any(a[0] not in ("/Polygon","/PolyLine") for page in actual for a in page):
        raise ValueError("only ordinary vertex declarations supported")
    errors=[]
    for p,(want,got) in enumerate(zip(wanted,actual),1):
        for j,(a,b) in enumerate(zip(want,got),1):
            fields=[name for name,x,y in zip(("subtype","rect","flags","vertices","intent"),(*a[:3],*a[3]),(*b[:3],*b[3])) if x!=y]
            if fields:errors.append({"page":p,"annotation":j,"fields":fields})
    missing=max(0,len(wanted)-len(actual));extra=max(0,len(actual)-len(wanted))
    counts_equal=[len(x) for x in wanted]==[len(x) for x in actual]
    return {"matched":not errors and not missing and not extra and counts_equal,"differences":errors,
            "expected_counts":[len(x) for x in wanted],"actual_counts":[len(x) for x in actual],"missing_pages":missing,"extra_pages":extra}

def main():
    from pypdf.errors import PyPdfError
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("candidate",type=Path);p.add_argument("--plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(8*1024*1024+1)
        result=review_plan(raw,read_bytes(a.candidate),a.plan_sha256)
    except (OSError,ValueError,TypeError,KeyError,InvalidOperation,PyPdfError):
        p.exit(2,"invalid or unavailable PDF annotation plan evidence\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
