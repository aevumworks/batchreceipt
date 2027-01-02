"""Verify one representative per explicitly approved complete country/state/city tuple."""
import argparse
import hashlib
import json
from pathlib import Path


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate JSON member")
        out[k]=v
    return out


def review(approved, representatives):
    if not isinstance(approved,list) or not approved or len(approved)>100000:
        raise ValueError("bounded selected asset roster required")
    seen={};groups={};unresolved=[]
    for r in approved:
        if not isinstance(r,dict) or set(r)!={"id","country","state","city"}:
            raise ValueError("asset fields")
        k=r["id"]
        if not isinstance(k,str) or not k or k in seen:raise ValueError("unique nonempty asset IDs required")
        coords=tuple(r[f] for f in ("country","state","city"))
        if any(v is not None and not isinstance(v,str) for v in coords):
            raise ValueError("place text or null")
        if any(v is None or not v.strip() for v in coords):
            seen[k]=None;unresolved.append(k);continue
        seen[k]=coords;groups.setdefault(coords,[]).append(k)
    if not groups:raise ValueError("no complete place evidence")
    actual={};unexpected=[]
    if not isinstance(representatives,list) or len(representatives)>100000:
        raise ValueError("bounded observed ID roster")
    ids=set()
    for k in representatives:
        if not isinstance(k,str) or not k or k in ids:raise ValueError("unique nonempty observed IDs")
        ids.add(k)
        if k not in seen or seen[k] is None:unexpected.append(k);continue
        actual.setdefault(seen[k],[]).append(k)
    missing=sorted(groups.keys()-actual.keys())
    repeated=sorted(g for g,items in actual.items() if len(items)!=1)
    return {"matched":not(missing or repeated or unexpected),"complete_groups":len(groups),
            "observed_complete_groups":len(actual),"missing_places":[list(g) for g in missing],
            "multiple_representatives":[list(g) for g in repeated],"unexpected_asset_ids":sorted(unexpected),
            "unresolved_source_ids":sorted(unresolved),
            "scope":"exact complete text tuples in selected roster; unresolved locations separately listed"}


def read(path):
    with Path(path).open("rb") as f:data=f.read(8*1024*1024+1)
    if len(data)>8*1024*1024:raise ValueError("byte budget")
    return data


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved");p.add_argument("representatives");p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        raw=read(a.approved)
        if hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:raise ValueError("approval pin")
        r=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.representatives),object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,RecursionError):print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r["matched"])
if __name__=="__main__":raise SystemExit(main())
