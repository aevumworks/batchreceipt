"""Assess approved source/preview pairs from one bounded snapshot per pair."""
import argparse,hashlib,json,re
from pathlib import Path,PurePosixPath
from batchreceipt import unique_object
from examples.image_share_format_receipt import review as format_review
from examples.preview_signal_receipt import review as signal_review
MAX_BYTES=64*1024*1024

def literal(s):
    if type(s) is not str or not 1<=len(s)<=2048 or "\\" in s or ":" in s or any(c in ("",".","..") for c in s.split("/")) or "\0" in s:
        raise ValueError("literal relative path required")
    return s

def validate(plan):
    if type(plan) is not dict or set(plan)!={"version","pairs"} or type(plan["version"]) is not int or plan["version"]!=1 or type(plan["pairs"]) is not list or not 1<=len(plan["pairs"])<=16:raise ValueError("bounded explicit pair plan")
    ids=set();previews=set()
    for row in plan["pairs"]:
        if type(row) is not dict or set(row)!={"id","source","source_sha256","preview"} or type(row["id"]) is not int or row["id"]<=0 or row["id"] in ids:raise ValueError("unique pair IDs")
        src=literal(row["source"]);pv=literal(row["preview"])
        if src==pv or pv in previews or not isinstance(row["source_sha256"],str) or not re.fullmatch("[0-9a-f]{64}",row["source_sha256"]):raise ValueError("explicit distinct preview and source pin")
        previews.add(pv);ids.add(row["id"])
    return plan

def read_bounded(path,limit):
    with path.open("rb") as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError("file budget")
    return raw

def snapshot(root,name):
    try:
        p=root
        for item in PurePosixPath(name).parts:
            p=p/item
            if p.is_symlink():raise ValueError("symlink source not admitted")
        if not p.is_file() or not p.resolve().is_relative_to(root):raise ValueError("regular in-root file required")
        return read_bounded(p,MAX_BYTES)
    except (ValueError,OSError):return None

def review_pair(root,row):
    a=snapshot(root,row["source"]);b=snapshot(root,row["preview"])
    source_ok=a is not None and hashlib.sha256(a).hexdigest()==row["source_sha256"]
    def header(raw,path):
        return format_review(raw,Path(path).suffix,decode=False) if raw is not None else {"status":"unavailable"}
    source=header(a,row["source"]) if source_ok else {"status":"unavailable","source_pin_match":False}
    preview=header(b,row["preview"])
    signal={"outcome":"unavailable"}
    if source_ok and b is not None:
        try:signal=signal_review(a,b,row["source_sha256"])
        except Exception:pass
    states=[source["status"],preview["status"],signal["outcome"]]
    mismatch=any(s=="review" for s in states)
    outcome="unavailable" if any(s in ("unavailable","not_assessed") for s in states) else "review" if mismatch else "pass"
    return {"id":row["id"],"source_pin_match":source_ok,"source_header":source,"preview_header":preview,"signal":signal,"known_mismatch":mismatch,"outcome":outcome}

def assess(root,plan):
    root=Path(root).resolve(strict=True)
    if not root.is_dir():raise ValueError("explicit archive root required")
    rows=[review_pair(root,row) for row in validate(plan)["pairs"]]
    states=[r["outcome"] for r in rows]
    return {"pairs":rows,"known_mismatch":any(r["known_mismatch"] for r in rows),
            "outcome":"unavailable" if "unavailable" in states else "review" if "review" in states else "pass",
            "scope":"literal suffix/header and conservative black-preview collapse only; not identity, complete archive or image similarity"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        raw=read_bounded(a.plan,256*1024)
        if hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("approved plan pin")
        r=assess(a.root,json.loads(raw,object_pairs_hook=unique_object));r["plan_sha256"]=a.require_plan_sha256
    except (ValueError,OSError,TypeError):p.exit(2,"Photo preview batch evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return {"pass":0,"review":1,"unavailable":2}[r["outcome"]]
if __name__=="__main__":raise SystemExit(main())
