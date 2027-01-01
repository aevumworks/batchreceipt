"""Review an explicit local media path roster; never rename or scan the disk."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import unicodedata

MAX_ROWS=8192
MAX_BYTES=4*1024*1024
LABEL=re.compile(r"^Season ([0-9]{1,4})(,?) Episode ([0-9]{1,4})( .+)?$",re.IGNORECASE|re.ASCII)
CANON=re.compile(r"^S([0-9]{1,4})E([0-9]{1,4})( .+)?$",re.IGNORECASE|re.ASCII)
PARENT=re.compile(r"^Season ([0-9]{1,4})$",re.IGNORECASE|re.ASCII)
EXT={".mp4",".mkv",".avi",".mov",".m4v",".webm"}

def key(path):
    return unicodedata.normalize("NFC",path).casefold()

def valid_path(raw):
    if not isinstance(raw,str) or not 1<=len(raw)<=1024 or "\\" in raw or any(ord(c)<32 for c in raw):
        raise ValueError("relative slash-separated paths only")
    if any(not p or p in (".","..") or ":" in p for p in raw.split("/")) or "/" not in raw:
        raise ValueError("path components")
    return PurePosixPath(raw)

def review(paths):
    if not isinstance(paths,list) or not 1<=len(paths)<=MAX_ROWS:
        raise ValueError("explicit path roster required")
    if len(set(map(str,paths)))!=len(paths):
        raise ValueError("duplicate input path")
    rows=[]; identities={}; names={}
    for raw in paths:
        p=valid_path(raw);row={"path":raw,"issues":[]}
        label=LABEL.fullmatch(p.stem);canon=CANON.fullmatch(p.stem)
        parent=PARENT.fullmatch(p.parent.name)
        if p.suffix.lower() not in EXT or not parent or not (label or canon):
            row["issues"].append("unassessed_name")
        else:
            season,episode=int((label or canon)[1]),int(label[3] if label else canon[2])
            row["season"],row["episode"]=season,episode
            if season!=int(parent[1]): row["issues"].append("folder_season_disagrees")
            if label and label[2]:
                row["issues"].append("comma_between_explicit_labels")
                row["candidate"]=str(p.with_name(f"S{season:02d}E{episode:02d}{label[4] or ''}{p.suffix}"))
            ident=(key(str(p.parent.parent)),season,episode)
            identities.setdefault(ident,[]).append(row)
        # Collision checks also include unchanged and unassessed input names.
        names.setdefault(key(row.get("candidate",raw)),[]).append(row)
        rows.append(row)
    for group in identities.values():
        if len(group)>1:
            for row in group: row["issues"].append("duplicate_episode_identity")
    for group in names.values():
        if len(group)>1:
            for row in group: row["issues"].append("candidate_name_collision")
    return {"matched":all(not row["issues"] for row in rows),"rows":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster",type=Path);a=p.parse_args()
    try:
        with a.roster.open("rb") as f: data=f.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise ValueError("roster budget")
        r=review(json.loads(data.decode("utf-8")))
    except (ValueError,OSError,UnicodeError):
        p.exit(2,"Episode roster unavailable\n")
    print(json.dumps(r,ensure_ascii=False,sort_keys=True))
    return int(not r["matched"])
if __name__=="__main__":
    raise SystemExit(main())
