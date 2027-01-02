"""Check actual restored regular files against a pinned per-path contract."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys

PLAN_LIMIT=1024*1024
TOTAL_LIMIT=64*1024*1024

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key]=value
    return result

def load_plan(path,digest):
    with Path(path).open("rb") as stream:
        raw=stream.read(PLAN_LIMIT+1)
    if len(raw)>PLAN_LIMIT or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("plan size or digest")
    return validate_plan(json.loads(raw,object_pairs_hook=unique))

def validate_plan(plan):
    if not isinstance(plan,list) or not 1<=len(plan)<=512:
        raise ValueError("plan roster")
    seen=set()
    for row in plan:
        if not isinstance(row,dict) or set(row)!={"path","sha256","mtime_ns","link_group"}:
            raise ValueError("row shape")
        name=row["path"]
        if not isinstance(name,str) or not name or len(name)>512 or "\\" in name or "\x00" in name or ":" in name or any(p in ("",".","..") for p in name.split("/")) or PurePosixPath(name).is_absolute() or name in seen:
            raise ValueError("unsupported path or duplicate")
        seen.add(name)
        if not isinstance(row["sha256"],str) or not re.fullmatch("[0-9a-f]{64}",row["sha256"]):
            raise ValueError("file digest")
        mtime=row["mtime_ns"]
        group=row["link_group"]
        if (mtime is not None and type(mtime) is not int) or not isinstance(group,str) or not group or len(group)>128:
            raise ValueError("mtime or group")
    return plan

def review(root,plan):
    validate_plan(plan)
    root=Path(root)
    if not stat.S_ISDIR(root.lstat().st_mode):
        raise ValueError("root must be a real directory")
    results=[]
    groups={}
    identities={}
    total=0
    for row in plan:
        name=row["path"]
        path=root
        reasons=[]
        try:
            parts=name.split("/")
            for part in parts[:-1]:
                path=path/part
                if not stat.S_ISDIR(path.lstat().st_mode):
                    raise ValueError("non-directory component")
            path=path/parts[-1]
            info=path.lstat()
        except FileNotFoundError:
            results.append({"path":name,"reasons":["missing"]})
            continue
        if not stat.S_ISREG(info.st_mode) or not info.st_ino:
            raise ValueError("regular file identity unavailable")
        if info.st_size<0 or total+info.st_size>TOTAL_LIMIT:
            raise ValueError("file byte budget")
        total+=info.st_size
        with path.open("rb") as file:
            actual=file.read(info.st_size+1)
        after=path.lstat()
        if len(actual)!=info.st_size or (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns)!=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns):
            raise ValueError("file changed during review")
        if hashlib.sha256(actual).hexdigest()!=row["sha256"]:
            reasons.append("content")
        if row["mtime_ns"] is not None and row["mtime_ns"]!=info.st_mtime_ns:
            reasons.append("mtime")
        identity=(info.st_dev,info.st_ino)
        group=row["link_group"]
        if group in groups and groups[group]!=identity:
            reasons.append("group-split")
        if identity in identities and identities[identity]!=group:
            reasons.append("group-merged")
        groups.setdefault(group,identity)
        identities.setdefault(identity,group)
        results.append({"path":name,"reasons":reasons})
    return {"matched":all(not r["reasons"] for r in results),"files":results}

def main(args=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("--plan-sha256",required=True)
    a=p.parse_args(args)
    try:
        result=review(a.root,load_plan(a.plan,a.plan_sha256))
        print(json.dumps(result,ensure_ascii=True))
        return 0 if result["matched"] else 1
    except (OSError,ValueError,TypeError,RecursionError) as exc:
        print(json.dumps({"unavailable":str(exc)}))
        return 2
if __name__=="__main__":
    sys.exit(main())
