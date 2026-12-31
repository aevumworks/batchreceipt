"""Verify explicitly paired local photo bytes and selected XMP sidecar fields."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import xml.etree.ElementTree as ET

from batchreceipt import output_parts,portable_name_key,valid_sha256,valid_record_identity,ContractError
from examples.png_xmp_receipt import metadata,check_plan,unique,MAX_XML

MAX_ROWS=512
MAX_PHOTO=64*1024*1024
MAX_TOTAL=512*1024*1024

def load_plan(plan):
    if type(plan) is not list or not 1<=len(plan)<=MAX_ROWS:raise ValueError("bounded roster required")
    ids=set();paths=set();rows=[]
    for row in plan:
        if type(row) is not dict or set(row)!={"id","photo","sidecar","source_sha256","tags","captions"}:raise ValueError("explicit paired row required")
        ident=row["id"]
        if not valid_record_identity(ident) or ident in ids or not valid_sha256(row["source_sha256"]):raise ValueError("unique id and source digest required")
        ids.add(ident)
        p,s=output_parts(row["photo"]),output_parts(row["sidecar"])
        if len(p)>32 or len(s)>32 or Path(p[-1]).suffix.lower() not in (".jpg",".jpeg",".png") or Path(s[-1]).suffix.lower()!=".xmp":raise ValueError("explicit portable photo/XMP paths required")
        for parts in (p,s):
            k=tuple(portable_name_key(x) for x in parts)
            if k in paths:raise ValueError("each paired path must be distinct")
            paths.add(k)
        wanted=check_plan({k:row[k] for k in ("source_sha256","tags","captions")})
        rows.append((row,p,s,wanted))
    return rows

def ordinary(root,parts):
    path=root
    for i,part in enumerate(parts):
        path=path/part;st=path.lstat()
        flag=getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0)
        expected=stat.S_ISREG if i==len(parts)-1 else stat.S_ISDIR
        if flag or not expected(st.st_mode):raise ValueError("ordinary stable local file required")
    return path,st

def digest(path,limit):
    h=hashlib.sha256();count=0
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            count+=len(chunk)
            if count>limit:raise ValueError("photo byte budget")
            h.update(chunk)
    return h.hexdigest()

def review(root,plan):
    rows=load_plan(plan)
    info=root.lstat()
    if not stat.S_ISDIR(info.st_mode) or getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0):
        raise ValueError("ordinary local directory required")
    result=[];total=0;sidecars={}
    for row,p,s,wanted in rows:
        record={"id":row["id"],"photo":row["photo"],"sidecar":row["sidecar"],"photo_matches":None,"sidecar_matches":None}
        try:
            photo,ps=ordinary(root,p);total+=ps.st_size
            if total>MAX_TOTAL or ps.st_size>MAX_PHOTO:raise ValueError("photo budget")
            record["photo_matches"]=digest(photo,MAX_PHOTO)==row["source_sha256"]
        except FileNotFoundError:record["photo_matches"]=False;record["photo_status"]="missing"
        except (OSError,ValueError) as exc:record["photo_status"]=type(exc).__name__
        try:
            xml,ss=ordinary(root,s)
            if not ss.st_ino:raise ValueError("file identity unavailable")
            sidecars.setdefault((ss.st_dev,ss.st_ino),[]).append(record)
            with xml.open("rb") as f:raw=f.read(MAX_XML+1)
            if len(raw)>MAX_XML:raise ValueError("sidecar budget")
            observed=metadata(raw.decode("utf-8-sig"))
            record["sidecar_matches"]=observed==wanted
            record["metadata_axes"]={k:observed[k]==wanted[k] for k in wanted}
        except FileNotFoundError:record["sidecar_matches"]=False;record["sidecar_status"]="missing"
        except (OSError,ValueError,TypeError,ET.ParseError) as exc:record["sidecar_status"]=type(exc).__name__
        result.append(record)
    for items in sidecars.values():
        if len(items)>1:
            for item in items:item["sidecar_matches"]=False;item["sidecar_status"]="shared_file_identity"
    for item in result:
        a,b=item["photo_matches"],item["sidecar_matches"]
        item["status"]="unavailable" if a is None or b is None else "matched" if a and b else "different"
    code=2 if any(x["status"]=="unavailable" for x in result) else 1 if any(x["status"]!="matched" for x in result) else 0
    return {"matched":code==0,"exit":code,"rows":result}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("plan",type=Path);p.add_argument("--require-plan-sha256",required=True);a=p.parse_args(argv)
    try:
        with a.plan.open("rb") as f:raw=f.read(4*1024*1024+1)
        if len(raw)>4*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_plan_sha256:raise ValueError("approved plan pin or size")
        r=review(a.root,json.loads(raw,object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,ContractError) as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(r,sort_keys=True));return r["exit"]
if __name__=="__main__":raise SystemExit(main())
