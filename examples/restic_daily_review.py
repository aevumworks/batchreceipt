"""Read-only review of a single restic snapshot group and daily dry-run plan."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re

STAMP=re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})")
ID=re.compile(r"[0-9a-f]{64}")

def roster(rows):
    if rows is None: rows=[]
    if not isinstance(rows,list) or len(rows)>100_000: raise ValueError("invalid snapshot roster")
    result={}
    for item in rows:
        if not isinstance(item,dict): raise ValueError("invalid snapshot record")
        i,t=item.get("id"),item.get("time")
        if not isinstance(i,str) or not ID.fullmatch(i) or i in result:
            raise ValueError("unique full snapshot ID required")
        if not isinstance(t,str) or not STAMP.fullmatch(t): raise ValueError("supported explicit timestamp required")
        result[i]=(t,datetime.fromisoformat(t.replace("Z","+00:00")))
    return result

def review(original, plan, quota):
    if type(quota) is not int or not (quota == -1 or quota > 0): raise ValueError("positive daily quota or -1 required")
    src=roster(original)
    if not src: raise ValueError("empty input group")
    if not isinstance(plan,list) or len(plan)!=1 or not isinstance(plan[0],dict):
        raise ValueError("exactly one independently selected snapshot group required")
    group=plan[0]
    if "keep" not in group or "remove" not in group: raise ValueError("explicit keep and remove required")
    keep,remove=roster(group["keep"]),roster(group["remove"])
    if keep.keys() & remove.keys() or src != (keep | remove):
        raise ValueError("dry-run does not partition the pinned snapshot IDs and times")
    dates={}
    for i,(raw,stamp) in src.items():
        day=stamp.date()
        if day not in dates or stamp>dates[day][0]:
            dates[day]=(stamp,{i})
        elif stamp==dates[day][0]: dates[day][1].add(i)
    # Require an explicit ordering convention: latest UTC instant for each
    # stored local calendar day; choose the newest distinct day buckets.
    # Ties between different day buckets are rejected as ambiguous.
    ordered=sorted(dates, key=lambda d:dates[d][0],reverse=True)
    for a,b in zip(ordered,ordered[1:]):
        if dates[a][0]==dates[b][0]: raise ValueError("equal instants across day buckets are ambiguous")
    required=ordered if quota==-1 else ordered[:quota]
    missing=[str(d) for d in required if not (dates[d][1]&keep.keys())]
    return {"review":"daily-coverage-only","required_day_count":len(required),
            "kept_day_count":len({t.date() for _,t in keep.values()}),
            "missing_required_days":missing,"coverage_matches":not missing,
            "partition_matches":True}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshots",type=Path)
    parser.add_argument("dry_run",type=Path)
    parser.add_argument("--keep-daily",type=int,required=True)
    args=parser.parse_args()
    try:
        for p in (args.snapshots,args.dry_run):
            if p.stat().st_size>32_000_000:raise ValueError("input exceeds byte budget")
        out=review(json.loads(args.snapshots.read_text(encoding="utf8")),json.loads(args.dry_run.read_text(encoding="utf8")),args.keep_daily)
    except (ValueError,OSError) as exc: parser.error(str(exc))
    print(json.dumps(out))
    return 0 if out["coverage_matches"] else 1

if __name__=="__main__": raise SystemExit(main())
