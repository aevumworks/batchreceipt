"""Check literal text (including spaces) from a pinned PDF page and extraction policy."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path

def check_plan(plan):
    if not isinstance(plan,dict) or set(plan)!={"page","space_width","text"}:raise ValueError("plan fields")
    p,w,t=plan["page"],plan["space_width"],plan["text"]
    if type(p) is not int or not 0<=p<=100000 or (w is not None and (type(w) is not int or not 1<=w<=10000)):
        raise ValueError("page or width")
    if not isinstance(t,str) or len(t)>1000000:raise ValueError("approved text")
def review(plan,observed):
    check_plan(plan)
    if not isinstance(observed,str) or len(observed)>1000000:raise ValueError("observed text")
    expected=plan["text"]
    i=next((i for i,(a,b) in enumerate(zip(expected,observed)) if a!=b),min(len(expected),len(observed)))
    return {"match":expected==observed,"expected_length":len(expected),"observed_length":len(observed),
            "first_difference":None if expected==observed else i}
def capture(raw,plan):
    check_plan(plan)
    from pypdf import PdfReader
    reader=PdfReader(BytesIO(raw))
    if plan["page"]>=len(reader.pages):raise ValueError("page unavailable")
    opts={} if plan["space_width"] is None else {"space_width":plan["space_width"]}
    return reader.pages[plan["page"]].extract_text(**opts)

def read(path,limit,pin):
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("source pin")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("pdf",type=Path)
    p.add_argument("--require-plan-sha256",required=True);p.add_argument("--require-pdf-sha256",required=True);a=p.parse_args()
    try:
        plan=json.loads(read(a.plan,4*1024*1024,a.require_plan_sha256))
        raw=read(a.pdf,16*1024*1024,a.require_pdf_sha256)
        from pypdf.errors import PdfReadError
        try:observed=capture(raw,plan)
        except PdfReadError as exc:raise ValueError("PDF unavailable") from exc
        result=review(plan,observed)
    except (OSError,ValueError,TypeError,ImportError):p.exit(2,"PDF text evidence unavailable\n")
    print(json.dumps(result,sort_keys=True));return int(not result["match"])
if __name__=="__main__":raise SystemExit(main())
