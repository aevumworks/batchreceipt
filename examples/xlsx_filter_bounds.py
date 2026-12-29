"""Verify a flat header/index-free export's explicitly approved AutoFilter rectangle."""
import argparse,hashlib,json
from pathlib import Path
from examples.xlsx_merge_receipt import S,tag,rectangle,selected_worksheet

def column(number):
    if type(number) is not int or not 1<=number<=16384:raise ValueError("Excel column bound")
    chars=[]
    while number:
        number,rest=divmod(number-1,26);chars.append(chr(65+rest))
    return "".join(reversed(chars))

def expected(plan):
    if (type(plan) is not dict or set(plan)!={"sheet","start_row","start_col","data_rows","columns"}
            or type(plan["sheet"]) is not str or not plan["sheet"] or len(plan["sheet"])>31):
        raise ValueError("explicit flat export plan required")
    r,c,n,m=(plan[k] for k in ("start_row","start_col","data_rows","columns"))
    if (any(type(v) is not int for v in (r,c,n,m)) or r<0 or c<0 or n<1 or m<1
            or r+n+1>1048576 or c+m>16384):
        raise ValueError("flat header and nonempty data within Excel bounds required")
    return f"{column(c+1)}{r+1}:{column(c+m)}{r+n+1}"

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError("duplicate plan key")
        out[k]=v
    return out

def review(path,plan_bytes,pin):
    if type(plan_bytes) is not bytes or not 0<len(plan_bytes)<=16384 or hashlib.sha256(plan_bytes).hexdigest()!=pin:
        raise ValueError("approved export plan pin")
    plan=json.loads(plan_bytes.decode("utf8"),object_pairs_hook=unique)
    wanted=expected(plan)
    page=selected_worksheet(Path(path),plan["sheet"])
    elements=page.findall(tag(S,"autoFilter"))
    if len(elements)>1:raise ValueError("ambiguous AutoFilter")
    observed=elements[0].get("ref") if elements else None
    if not elements:status="missing"
    else:
        try:rectangle(observed if observed is not None else "")
        except ValueError:status="invalid"
        else:status="matched" if observed==wanted else "different"
    return {"matched":status=="matched","range_status":status,"expected_range":wanted,
            "observed_range":observed if isinstance(observed,str) and len(observed)<=32 else None,
            "scope":"flat_header_index_free_export_range"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xlsx",type=Path);p.add_argument("plan",type=Path)
    p.add_argument("--require-plan-sha256",required=True);a=p.parse_args()
    try:
        with a.plan.open("rb") as f:raw=f.read(16385)
        result=review(a.xlsx,raw,a.require_plan_sha256)
    except Exception as error:p.exit(2,"filter range evidence unavailable ("+type(error).__name__+")\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
