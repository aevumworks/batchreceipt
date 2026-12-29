"""Check a pinned roster of approved and delivered Word bookmark declarations."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from batchreceipt import output_parts,portable_name_key,valid_sha256,unique_object,bad_constant,ContractError
from examples.docx_bookmark_receipt import compare
from examples.pptx_slide_sequence_receipt import MAX_BYTES

MAX_PLAN=1024*1024
MAX_TOTAL=128*1024*1024
UNAVAILABLE=(OSError,ValueError,TypeError,KeyError,RuntimeError,BadZipFile,ET.ParseError,RecursionError,ContractError)

def ordinary(path,directory=False):
    st=path.lstat()
    if (not (stat.S_ISDIR(st.st_mode) if directory else stat.S_ISREG(st.st_mode))
        or getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)):
        raise ValueError("ordinary settled local paths required")
    return st

def settled_read(path,limit):
    info=ordinary(path)
    if info.st_size>limit:raise ValueError("file byte budget")
    with path.open("rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or a.st_size>limit:raise ValueError("file byte budget")
        data=f.read(limit+1);b=os.fstat(f.fileno())
    if len(data)!=a.st_size or len(data)>limit or (a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_size,b.st_mtime_ns,b.st_ctime_ns):
        raise ValueError("file changed while reading")
    return data

def validate(plan):
    if not isinstance(plan,dict) or set(plan)!={"schema","jobs"} or plan["schema"]!="batchreceipt.docx-bookmark-batch.v1":
        raise ValueError("invalid plan")
    jobs=plan["jobs"]
    if not isinstance(jobs,list) or not 1<=len(jobs)<=128:raise ValueError("bounded roster required")
    ids=set();files=set();sources={}
    for job in jobs:
        if not isinstance(job,dict) or set(job)!={"id","approved","approved_sha256","file"}:raise ValueError("invalid job")
        ident=job["id"]
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",ident) or ident in ids:raise ValueError("invalid job ID")
        ids.add(ident)
        for key in ("approved","file"):
            name=job[key]
            if not isinstance(name,str) or len(name)>200 or len(output_parts(name))!=1 or not name.lower().endswith(".docx"):
                raise ValueError("one portable DOCX filename required")
        dest=portable_name_key(job["file"])
        if dest in files:raise ValueError("duplicate or aliased output")
        files.add(dest)
        if not valid_sha256(job["approved_sha256"]):raise ValueError("missing source pin")
        src=portable_name_key(job["approved"])
        pair=(job["approved"],job["approved_sha256"])
        if src in sources and sources[src]!=pair:raise ValueError("ambiguous approved source")
        sources[src]=pair
    return jobs

def observe(approved,stage,plan_file,pin):
    ordinary(approved,True);ordinary(stage,True)
    if approved.resolve()==stage.resolve():raise ValueError("approved and stage must be separate")
    raw=settled_read(plan_file,MAX_PLAN)
    if not valid_sha256(pin) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("plan SHA mismatch")
    jobs=validate(json.loads(raw.decode("utf-8"),object_pairs_hook=unique_object,parse_constant=bad_constant))
    remaining=MAX_TOTAL;refs={}
    # All source pins and source semantics are checked before inspecting outputs.
    for job in jobs:
        name=job["approved"]
        if name not in refs:
            data=settled_read(approved/name,min(remaining,MAX_BYTES));remaining-=len(data)
            compare(data,data,job["approved_sha256"])
            refs[name]=data
    output=[]
    for job in jobs:
        row={"id":job["id"],"file":job["file"],"status":"unavailable"}
        try:
            data=settled_read(stage/job["file"],min(remaining,MAX_BYTES));remaining-=len(data)
        except FileNotFoundError:row["status"]="missing"
        except UNAVAILABLE:pass
        else:
            if not data:row["status"]="empty"
            else:
                try:r=compare(refs[job["approved"]],data,job["approved_sha256"])
                except UNAVAILABLE:pass
                else:row.update(status="match" if r["matched"] else "different",receipt=r)
        output.append(row)
    statuses={row["status"] for row in output}
    code=2 if "unavailable" in statuses else int(statuses!={"match"})
    return {"scope":"selected_docx_bookmark_batch","plan_sha256":pin,
            "matches":None if code==2 else code==0,"producer_executed":False,"jobs":output},code

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("approved","stage","plan"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:r,code=observe(a.approved,a.stage,a.plan,a.require_plan_sha256)
    except UNAVAILABLE:p.exit(2,"DOCX batch review unavailable or invalid pinned plan\n")
    print(json.dumps(r,sort_keys=True));return code
if __name__=="__main__":raise SystemExit(main())
