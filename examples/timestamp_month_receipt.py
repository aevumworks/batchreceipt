"""Compare one CSV's monthly record membership under two explicit reporting zones."""
import argparse
import csv
from datetime import datetime
import json
import re
import sys
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

STAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])\Z")


def parse_stamp(text):
    if not STAMP.fullmatch(text) or text.endswith("-00:00"):
        raise ValueError("expected full timestamp with known explicit offset or Z")
    return datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)


def parse_month(text):
    if not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])",text):
        raise ValueError("expected YYYY-MM")
    year, month = map(int,text.split("-"))
    if year == 0:
        raise ValueError("year must be positive")
    return year,month


def load(path,key,timestamp):
    if key == timestamp:
        raise ValueError("key and timestamp must be independent columns")
    with open(path,encoding="utf-8-sig",newline="") as stream:
        reader=csv.reader(stream,strict=True)
        names=next(reader,None)
        if not names or len(set(names))!=len(names) or key not in names or timestamp not in names:
            raise ValueError("missing or duplicate CSV headers")
        ki,ti=names.index(key),names.index(timestamp)
        rows={}
        for row in reader:
            if len(row)!=len(names):
                raise ValueError(f"malformed CSV row ending on line {reader.line_num}")
            k=row[ki]
            if not k.strip() or k in rows:
                raise ValueError(f"blank or duplicate key on line {reader.line_num}")
            try:
                rows[k]=parse_stamp(row[ti])
            except ValueError as exc:
                raise ValueError(f"invalid timestamp on line {reader.line_num}: {exc}") from None
        return rows


def audit(rows,month,first,second):
    target=parse_month(month)
    if not rows:
        raise ValueError("no data rows to compare")
    za,zb=ZoneInfo(first),ZoneInfo(second)
    count_a=count_b=0
    changes=[]
    for key,t in sorted(rows.items()):
        if t.tzinfo is None or t.utcoffset() is None:
            raise ValueError("timestamp must represent an explicit instant")
        a,b=t.astimezone(za),t.astimezone(zb)
        in_a=(a.year,a.month)==target
        in_b=(b.year,b.month)==target
        count_a+=in_a
        count_b+=in_b
        if in_a!=in_b:
            changes.append({"key":key,"first_local":a.isoformat(),"second_local":b.isoformat(),
                            "membership":"first_only" if in_a else "second_only"})
    return {"month":month,"first_zone":first,"second_zone":second,"records":len(rows),
            "first_count":count_a,"second_count":count_b,"count_delta":count_b-count_a,
            "first_only":sum(r["membership"]=="first_only" for r in changes),
            "second_only":sum(r["membership"]=="second_only" for r in changes),
            "changed_membership":len(changes),"changes":changes}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv")
    p.add_argument("--key",required=True)
    p.add_argument("--timestamp",required=True)
    p.add_argument("--month",required=True)
    p.add_argument("--first-zone",required=True)
    p.add_argument("--second-zone",required=True)
    args=p.parse_args(argv)
    try:
        result=audit(load(args.csv,args.key,args.timestamp),args.month,args.first_zone,args.second_zone)
    except ZoneInfoNotFoundError as exc:
        p.error(f"unknown or unavailable reporting timezone: {exc}; install tzdata if needed")
    except (OSError,ValueError,OverflowError,csv.Error) as exc:
        p.error(str(exc))
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return int(bool(result["changed_membership"]))


if __name__=="__main__":
    sys.exit(main())

