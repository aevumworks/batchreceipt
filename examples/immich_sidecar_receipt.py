"""Compare independently approved gallery sidecar identities to a catalog export."""
import argparse,hashlib,json
from pathlib import Path


def check(plan,actual):
    def index(rows):
        if type(rows) is not list or not 1<=len(rows)<=512:raise ValueError("invalid roster")
        result={}
        for r in rows:
            if (type(r) is not dict or set(r)!={"asset","sidecar"} or type(r["asset"]) is not str
                or not r["asset"] or r["asset"] in result or (r["sidecar"] is not None and type(r["sidecar"]) is not str)):
                raise ValueError("invalid or duplicate asset")
            result[r["asset"]]=r["sidecar"]
        return result
    wanted,observed=index(plan),index(actual)
    if set(wanted)!=set(observed):raise ValueError("asset roster mismatch")
    identities=[x for x in wanted.values() if x is not None]
    if len(set(identities))!=len(identities):raise ValueError("approved independent pairs must be distinct")
    errors=[k for k in sorted(wanted) if wanted[k]!=observed[k]]
    shared=sorted({v for v in observed.values() if v is not None and list(observed.values()).count(v)>1})
    return dict(accepted=not errors and not shared,differing_assets=errors,shared_sidecars=shared)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("plan",type=Path);p.add_argument("catalog",type=Path);p.add_argument("--sha256",required=True)
    a=p.parse_args()
    def load(path,digest=None):
        with path.open("rb") as f:raw=f.read(256*1024+1)
        if len(raw)>256*1024 or (digest is not None and hashlib.sha256(raw).hexdigest()!=digest):raise ValueError("input size or plan digest mismatch")
        def unique(pairs):
            out={}
            for k,v in pairs:
                if k in out:raise ValueError("duplicate JSON key")
                out[k]=v
            return out
        return json.loads(raw,object_pairs_hook=unique)
    try:r=check(load(a.plan,a.sha256),load(a.catalog))
    except (ValueError,TypeError,OSError) as exc:
        print(json.dumps({"accepted":False,"error":str(exc)}));return 2
    print(json.dumps(r));return int(not r["accepted"])

if __name__=="__main__":raise SystemExit(main())
