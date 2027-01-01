"""Read-only local media library name and sidecar bundle preflight."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import stat
from .episode_name_preflight import EXT, MAX_ROWS, key, review

SIDECAR={".srt",".ass",".ssa",".vtt",".sub",".idx",".sup",".aac",".ac3",
         ".eac3",".dts",".mp3",".flac",".mka"}
MAX_DEPTH=8

def inventory(root):
    root=Path(root)
    def blocked(st):
        return stat.S_ISLNK(st.st_mode) or bool(getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))
    if blocked(root.lstat()) or not root.is_dir():
        raise ValueError("ordinary directory required")
    files=[];occupied=[];skipped=[]
    stack=[(root,0)]
    while stack:
        folder,depth=stack.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                p=Path(entry.path); name=p.relative_to(root).as_posix()
                if len(occupied)>=MAX_ROWS or len(name)>1024:
                    raise ValueError("inventory bounds")
                occupied.append(name)
                st=entry.stat(follow_symlinks=False)
                if blocked(st):
                    skipped.append(name)
                elif stat.S_ISDIR(st.st_mode):
                    if depth>=MAX_DEPTH:
                        raise ValueError("inventory depth")
                    stack.append((p,depth+1))
                elif stat.S_ISREG(st.st_mode):
                    files.append(name)
                else:
                    skipped.append(name)
    return sorted(files),sorted(occupied),sorted(skipped)

def compare(files,occupied,skipped=()):
    videos=[x for x in files if PurePosixPath(x).suffix.lower() in EXT]
    relative=[x for x in videos if "/" in x]
    rows=review(relative)["rows"] if relative else []
    rows.extend({"path":x,"issues":["unassessed_name"]} for x in videos if "/" not in x)
    bypath={row["path"]:row for row in rows}
    stems={}
    for row in rows:
        p=PurePosixPath(row["path"])
        stems.setdefault((str(p.parent),p.stem),[]).append(row)
    companions=[]
    for raw in files:
        p=PurePosixPath(raw)
        if p.suffix.lower() not in SIDECAR:
            continue
        # Stop at dot-separated stem boundaries. Do not infer language or flags.
        stem=p.stem
        owners=[]
        for boundary in [i for i,c in enumerate(stem) if c=="."]+[len(stem)]:
            owners.extend(stems.get((str(p.parent),stem[:boundary]),[]))
        companion={"path":raw,"issues":[]}
        if len(owners)!=1:
            companion["issues"].append("unassociated_sidecar" if not owners else "ambiguous_sidecar_owner")
            for owner in owners:
                if "ambiguous_sidecar_owner" not in owner["issues"]:
                    owner["issues"].append("ambiguous_sidecar_owner")
        else:
            owner=owners[0];companion["owner"]=owner["path"]
            if "candidate" in owner:
                original=PurePosixPath(owner["path"])
                target=PurePosixPath(owner["candidate"])
                companion["candidate"]=str(p.with_name(target.stem+p.name[len(original.stem):]))
                companion["issues"].append("sidecar_requires_coordinated_name_review")
        companions.append(companion)
    existing={}
    for raw in occupied:
        existing.setdefault(key(raw),[]).append(raw)
    proposed={}
    for row in rows+companions:
        candidate=row.get("candidate")
        if candidate is not None:
            proposed.setdefault(key(candidate),[]).append(row)
            if any(x!=row["path"] for x in existing.get(key(candidate),[])):
                row["issues"].append("occupied_candidate")
    for group in proposed.values():
        if len(group)>1:
            for row in group: row["issues"].append("proposed_bundle_collision")
    return {"matched":bool(rows) and not skipped and all(not r["issues"] for r in rows+companions),
            "video_count":len(rows),"sidecar_count":len(companions),"unassessed_entries":list(skipped),
            "videos":rows,"sidecars":companions}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);a=p.parse_args()
    try:
        r=compare(*inventory(a.root))
    except (ValueError,OSError,UnicodeError):
        p.exit(2,"Media inventory unavailable\n")
    print(json.dumps(r,ensure_ascii=False,sort_keys=True))
    return int(not r["matched"])
if __name__=="__main__":
    raise SystemExit(main())
