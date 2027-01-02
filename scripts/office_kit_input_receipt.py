"""Find changed declared inputs to a fixed Office kit before building it."""
import argparse
import hashlib
import json
from pathlib import Path,PurePosixPath
import re


def verify(root,manifest):
    if set(manifest)!={"schema","files"} or manifest["schema"]!="batchreceipt.office-kit-inputs.v1":
        raise ValueError("explicit kit input manifest required")
    files=manifest["files"]
    if not isinstance(files,list) or not 1<=len(files)<=128:raise ValueError("bounded input roster")
    paths=set();rows=[]
    for entry in files:
        if set(entry)!={"path","mode","sha256"}:raise ValueError("invalid input entry")
        name=entry["path"];p=PurePosixPath(name)
        if (not isinstance(name,str) or not p.parts or p.is_absolute() or ".." in p.parts
                or "\\" in name or name in paths or str(p)!=name or ":" in name):
            raise ValueError("invalid or duplicate input path")
        paths.add(name)
        if entry["mode"] not in ("crlf-to-lf","exact") or not re.fullmatch("[0-9a-f]{64}",entry["sha256"]):
            raise ValueError("explicit byte treatment and digest required")
        path=root
        for part in p.parts:
            path=path/part
            if path.is_symlink():raise ValueError("ordinary settled local input paths required")
        if not path.exists():rows.append({"path":name,"status":"missing"});continue
        if not path.is_file() or path.stat().st_size>16*1024*1024:raise ValueError("input file unavailable")
        raw=path.read_bytes()
        if entry["mode"]=="crlf-to-lf":raw=raw.replace(b"\r\n",b"\n")
        actual=hashlib.sha256(raw).hexdigest()
        rows.append({"path":name,"status":"match" if actual==entry["sha256"] else "changed"})
    return {"matched":all(r["status"]=="match" for r in rows),"checked":len(rows),"rows":rows}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("root",type=Path);p.add_argument("manifest",type=Path);p.add_argument("sha256");a=p.parse_args()
    try:
        raw=a.manifest.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=a.sha256:raise ValueError("approved manifest pin mismatch")
        result=verify(a.root,json.loads(raw))
    except (OSError,ValueError,KeyError,TypeError) as exc:p.exit(2,f"Input evidence unavailable: {exc}\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

if __name__=="__main__":raise SystemExit(main())
