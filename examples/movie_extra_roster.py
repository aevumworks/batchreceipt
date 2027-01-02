"""Verify a selected movie's expected extra-item IDs are actually visible."""
import argparse
import hashlib
import json
from pathlib import Path

def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate JSON member")
        d[k]=v
    return d

def roster(rows,field):
    if not isinstance(rows,list) or len(rows)>100000:raise ValueError("bounded list required")
    result={}
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"movie",field}:raise ValueError("movie and exact item roster required")
        k=row["movie"]; ids=row[field]
        if not isinstance(k,str) or not k or k in result or not isinstance(ids,list) or len(ids)>100000:
            raise ValueError("unique movie IDs and bounded items required")
        if any(not isinstance(x,str) or not x for x in ids) or len(set(ids))!=len(ids):raise ValueError("unique item IDs required")
        result[k]=set(ids)
    return result

def review(approved,observed):
    a=roster(approved,"expected_extras");b=roster(observed,"visible_extras")
    if not a:raise ValueError("empty approval")
    owner={}
    for movie,ids in a.items():
        for item in ids:
            if item in owner:raise ValueError("extra assigned to multiple approved movies")
            owner[item]=movie
    findings=[]
    for k in sorted(a.keys()&b.keys()):
        missing=sorted(a[k]-b[k]);extra=sorted(b[k]-a[k])
        if missing or extra:findings.append({"movie":k,"missing":missing,"unexpected":extra})
    absent=sorted(a.keys()-b.keys());extra_movies=sorted(b.keys()-a.keys())
    return {"matched":not (findings or absent or extra_movies),
            "missing_movies":absent,"unexpected_movies":extra_movies,"differences":findings,
            "approved_movies":len(a),"approved_extras":len(owner)}


def read(path):
    with Path(path).open("rb") as f:raw=f.read(8*1024*1024+1)
    if len(raw)>8*1024*1024:raise ValueError("byte limit")
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("approved");p.add_argument("observed");p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("pin")
        result=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.observed),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,RecursionError):print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
