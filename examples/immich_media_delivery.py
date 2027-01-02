"""Read-only acceptance for approved media/sidecar bytes and a supplied catalog manifest."""
import argparse,hashlib,json,stat
from pathlib import Path
from batchreceipt import output_parts,portable_name_key,valid_sha256,valid_record_identity,ContractError
from examples.photo_xmp_pair_receipt import ordinary,digest
from examples.immich_sidecar_receipt import check
from examples.png_xmp_receipt import unique

MAX_MEDIA=512*1024*1024
MAX_SIDECAR=1024*1024
MAX_TOTAL=2*1024*1024*1024

def validate(plan):
    if type(plan) is not list or not 1<=len(plan)<=512:raise ValueError("explicit bounded roster")
    ids=set();names=set()
    for r in plan:
        if (type(r) is not dict or set(r)!={"asset","media","media_sha256","sidecar","sidecar_sha256"}
            or not valid_record_identity(r["asset"]) or r["asset"] in ids
            or not valid_sha256(r["media_sha256"]) or not valid_sha256(r["sidecar_sha256"])):
            raise ValueError("invalid approved media pair")
        ids.add(r["asset"])
        if type(r["media"]) is not str or r["sidecar"]!=r["media"]+".xmp":raise ValueError("explicit full-filename sidecar required")
        p,s=output_parts(r["media"]),output_parts(r["sidecar"])
        if len(p)>32 or len(s)>32 or Path(p[-1]).suffix.lower() not in (".jpg",".jpeg",".png",".mp4",".mov"):
            raise ValueError("unsupported media path")
        for v in (p,s):
            k=tuple(portable_name_key(x) for x in v)
            if k in names:raise ValueError("duplicate physical path label")
            names.add(k)
    return plan

def review(root,plan,catalog):
    root=Path(root)
    st=root.lstat()
    if not stat.S_ISDIR(st.st_mode) or getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",0):
        raise ValueError("stable ordinary root required")
    plan=validate(plan)
    catalog_result=check([dict(asset=r["asset"],sidecar=r["sidecar"]) for r in plan],catalog)
    results=[];physical={};legacy={};total=0
    for r in plan:
        item={"asset":r["asset"],"media_matches":None,"sidecar_matches":None}
        for key,limit in (("media",MAX_MEDIA),("sidecar",MAX_SIDECAR)):
            try:
                path,st=ordinary(root,output_parts(r[key]))
                total+=st.st_size
                if st.st_size>limit or total>MAX_TOTAL or not st.st_ino:raise ValueError("byte or physical identity budget")
                item[key+"_matches"]=digest(path,limit)==r[key+"_sha256"]
                physical.setdefault((st.st_dev,st.st_ino),[]).append((item,key))
            except FileNotFoundError:item[key+"_matches"]=False
            except (OSError,ValueError):item[key+"_matches"]=None
        # Legacy presence is a warning, not inferred catalog state.
        media=Path(r["media"]);stem=media.with_suffix(".xmp").as_posix()
        try:
            ordinary(root,output_parts(stem))
            legacy.setdefault(stem,[]).append(r["asset"])
        except FileNotFoundError:pass
        except (OSError,ValueError):item["legacy_unavailable"]=True
        results.append(item)
    for group in physical.values():
        if len(group)>1:
            for item,key in group:item[key+"_matches"]=False;item["shared_physical_identity"]=True
    warnings=[dict(path=p,assets=sorted(v)) for p,v in sorted(legacy.items())]
    unavailable=any(x["media_matches"] is None or x["sidecar_matches"] is None or x.get("legacy_unavailable") for x in results)
    accepted=catalog_result["accepted"] and all(x["media_matches"] and x["sidecar_matches"] for x in results) and not unavailable
    return dict(accepted=accepted,exit=0 if accepted else 2 if unavailable else 1,catalog=catalog_result,files=results,legacy_candidates=warnings)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path);p.add_argument("plan",type=Path);p.add_argument("catalog",type=Path);p.add_argument("--sha256",required=True)
    a=p.parse_args()
    def load(path,pin=None):
        with path.open("rb") as f:raw=f.read(512*1024+1)
        if len(raw)>512*1024 or (pin is not None and hashlib.sha256(raw).hexdigest()!=pin):raise ValueError("plan digest or size")
        return json.loads(raw,object_pairs_hook=unique)
    try:r=review(a.root,load(a.plan,a.sha256),load(a.catalog))
    except (OSError,ValueError,TypeError,ContractError):
        print(json.dumps({"accepted":False,"exit":2,"reason":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True));return r["exit"]
if __name__=="__main__":raise SystemExit(main())
