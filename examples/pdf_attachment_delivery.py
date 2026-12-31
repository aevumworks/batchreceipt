"""Verify the named embedded payload roster on a trusted local PDF."""
import argparse
import hashlib
import json
from pathlib import Path

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate key")
        out[k]=v
    return out

def info(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def review(plan,observed):
    if not isinstance(plan,dict) or not 1<=len(plan)<=256:raise ValueError("approved attachment roster required")
    for name,value in plan.items():
        if not isinstance(name,str) or not name or not isinstance(value,dict) or set(value)!={"bytes","sha256"}:
            raise ValueError("invalid attachment approval")
        if type(value["bytes"]) is not int or value["bytes"]<0 or not isinstance(value["sha256"],str) or len(value["sha256"])!=64 or any(c not in "0123456789abcdef" for c in value["sha256"]):
            raise ValueError("invalid attachment digest")
    changes=sorted(k for k in plan.keys()&observed.keys() if plan[k]!=observed[k])
    missing=sorted(plan.keys()-observed.keys());extra=sorted(observed.keys()-plan.keys())
    return {"match":not (changes or missing or extra),"changed":changes,"missing":missing,"extra":extra,"observed":observed}

def inspect_pdf(path):
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError
    if path.stat().st_size>32*1024*1024:raise ValueError("bounded trusted PDF")
    try:reader=PdfReader(path)
    except PdfReadError as exc:raise ValueError('PDF unavailable') from exc
    if reader.is_encrypted:raise ValueError("encrypted PDF unavailable")
    names={}
    for item in reader.attachment_list:
        name=item.name
        if not name or name in names or len(names)>=256:raise ValueError("ambiguous attachment roster")
        names[name]=info(item.content)
    return names

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f: raw=f.read(65537)
        if len(raw)>65536 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("plan pin")
        r=review(json.loads(raw,object_pairs_hook=unique),inspect_pdf(a.pdf))
    except (OSError,ValueError,TypeError,ImportError):
        p.exit(2,"attachment evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["match"])
if __name__=="__main__":raise SystemExit(main())
