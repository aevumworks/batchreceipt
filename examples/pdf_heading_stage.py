"""Emit verified page-boundary JSON only after every approved PDF line matches."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile

from examples.pdf_heading_receipt import accepted
from batchreceipt import unique_object

MAX_PDF=64*1024*1024
MAX_PLAN=256*1024
MAX_TEXT=2*1024*1024


def bounded(path, limit):
    with Path(path).open("rb") as f:
        raw=f.read(limit+1)
    if not raw or len(raw)>limit:
        raise ValueError("input exceeds budget")
    return raw


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(pdf, plan, plan_sha, mode="layout_compact"):
    from pypdf import PdfReader
    raw=bounded(pdf,MAX_PDF)
    contract_raw=bounded(plan,MAX_PLAN)
    if sha(contract_raw)!=plan_sha:
        raise ValueError("plan digest mismatch")
    spec=json.loads(contract_raw,object_pairs_hook=unique_object)
    if (type(spec) is not dict or set(spec)!={"version","source_sha256","pages"}
        or type(spec["version"]) is not int or spec["version"]!=1
        or spec["source_sha256"]!=sha(raw) or type(spec["pages"]) is not list
        or not 1<=len(spec["pages"])<=128):
        raise ValueError("invalid source or plan")
    for n,row in enumerate(spec["pages"],1):
        if (type(row) is not dict or set(row)!={"page","lines"} or type(row["page"]) is not int
            or row["page"]!=n or type(row["lines"]) is not list or not row["lines"]):
            raise ValueError("incomplete or reordered page roster")
        # Validate intended lines before opening source.
        accepted(row["lines"],"")
    doc=PdfReader(io.BytesIO(raw))
    if doc.is_encrypted or len(doc.pages)!=len(spec["pages"]):
        raise ValueError("PDF page roster mismatch")
    rows=[]
    used=0
    for row,page in zip(spec["pages"],doc.pages):
        if mode=="layout_compact":
            observed=page.extract_text(extraction_mode="layout",layout_mode_space_vertically=False)
        elif mode=="layout":
            observed=page.extract_text(extraction_mode="layout")
        elif mode=="plain":
            observed=page.extract_text()
        else:
            raise ValueError("unsupported mode")
        used+=len(observed)
        if used>MAX_TEXT: raise ValueError("text exceeds budget")
        if not accepted(row["lines"],observed):
            raise ValueError(f"page {row['page']} did not match approved lines")
        rows.append({"page":row["page"],"lines":observed.splitlines()})
    return (json.dumps(dict(version=1,source_sha256=sha(raw),plan_sha256=plan_sha,pages=rows),
                       ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode("utf-8")


def publish(target, data):
    target=Path(target)
    fd,name=tempfile.mkstemp(prefix=".pdf-lines-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        if Path(name).read_bytes()!=data:
            raise ValueError("staged bytes did not match")
        os.link(name,target)  # fails rather than replacing an existing destination
    finally:
        Path(name).unlink()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("output",type=Path);p.add_argument("--plan-sha256",required=True)
    a=p.parse_args()
    try:
        data=prepare(a.pdf,a.plan,a.plan_sha256)
        publish(a.output,data)
    except Exception as exc:
        print(json.dumps({"accepted":False,"error":str(exc)}))
        return 1
    print(json.dumps({"accepted":True,"sha256":sha(data)}))
    return 0

if __name__=="__main__": raise SystemExit(main())
