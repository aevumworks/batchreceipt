"""Create a new verified restore tree from explicitly selected source files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from examples.restore_file_receipt import PLAN_LIMIT,TOTAL_LIMIT,unique,validate_plan,review

def prepare(roots,plan):
    if not isinstance(plan,list) or not 1<=len(plan)<=512:
        raise ValueError("bounded plan")
    if any(not isinstance(row,dict) or set(row)!={"path","sha256","mtime_ns","link_group","source"} or row["source"] not in ("local","snapshot") for row in plan):
        raise ValueError("explicit source selection required")
    contract=[{k:v for k,v in row.items() if k!="source"} for row in plan]
    validate_plan(contract)
    # Reject file/directory prefix conflicts before creating the output.
    paths={row["path"] for row in plan}
    for name in paths:
        parts=name.split("/")
        if any("/".join(parts[:n]) in paths for n in range(1,len(parts))):
            raise ValueError("file/directory conflict")
    for root in roots.values():
        if not stat.S_ISDIR(root.lstat().st_mode):
            raise ValueError("source root must be a real directory")
    selected=[]
    groups={}
    total=0
    for row in plan:
        path=roots[row["source"]]
        parts=row["path"].split("/")
        for name in parts[:-1]:
            path=path/name
            if not stat.S_ISDIR(path.lstat().st_mode):
                raise ValueError("non-directory source component")
        path=path/parts[-1]
        before=path.lstat()
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("regular source required")
        if before.st_size<0 or total+before.st_size>TOTAL_LIMIT:
            raise ValueError("aggregate byte budget")
        total+=before.st_size
        with path.open("rb") as stream:
            data=stream.read(before.st_size+1)
        after=path.lstat()
        def state(info):
            return info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns
        if state(before)!=state(after) or len(data)!=before.st_size:
            raise ValueError("source changed during read")
        if hashlib.sha256(data).hexdigest()!=row["sha256"]:
            raise ValueError("source digest mismatch")
        mtime=before.st_mtime_ns if row["mtime_ns"] is None else row["mtime_ns"]
        if row["mtime_ns"] is not None and mtime!=before.st_mtime_ns:
            raise ValueError("source timestamp mismatch")
        group=row["link_group"]
        if group in groups and groups[group]!=(data,mtime):
            raise ValueError("incompatible declared link group")
        groups[group]=(data,mtime)
        selected.append((row,data,mtime))
    return selected,contract

def reconcile(roots,plan,destination):
    destination=Path(destination)
    resolved=destination.resolve()
    for root in roots.values():
        r=root.resolve()
        if r==resolved or r in resolved.parents or resolved in r.parents:
            raise ValueError("destination must be separate from sources")
    selected,contract=prepare(roots,plan)
    destination.mkdir()
    first={}
    for row,data,mtime in selected:
        path=destination.joinpath(*row["path"].split("/"))
        path.parent.mkdir(parents=True,exist_ok=True)
        group=row["link_group"]
        if group in first:
            os.link(first[group],path)
        else:
            with path.open("xb") as stream:
                stream.write(data)
            os.utime(path,ns=(mtime,mtime))
            first[group]=path
    result=review(destination,contract)
    if not result["matched"]:
        raise ValueError("new tree failed independent verification")
    return result

def main(args=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("local",type=Path)
    p.add_argument("snapshot",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("destination",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args(args)
    try:
        with a.plan.open("rb") as stream:
            raw=stream.read(PLAN_LIMIT+1)
        if len(raw)>PLAN_LIMIT or hashlib.sha256(raw).hexdigest()!=a.plan_sha256:
            raise ValueError("plan size or digest")
        plan=json.loads(raw,object_pairs_hook=unique)
        result=reconcile({"local":a.local,"snapshot":a.snapshot},plan,a.destination)
        print(json.dumps(result,ensure_ascii=True))
        return 0
    except (ValueError,OSError,TypeError,RecursionError) as exc:
        print(json.dumps({"unavailable":str(exc)}))
        return 2

if __name__=="__main__":
    sys.exit(main())
