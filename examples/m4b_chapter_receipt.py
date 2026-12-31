"""Verify exact chapter roster of a trusted local M4B against independent approval."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess

MAX_BYTES=512*1024*1024
MAX_CHAPTERS=10000
MAX_TIME_US=30*86400*1000000

def plan(data):
    if type(data) is not list or len(data)>MAX_CHAPTERS:raise ValueError("bounded chapter list required")
    result=[];last=0
    for row in data:
        if type(row) is not dict or set(row)!={"title","start_us","end_us"}:
            raise ValueError("explicit chapter fields required")
        title,start,end=row["title"],row["start_us"],row["end_us"]
        if type(title) is not str or len(title)>4096 or any(type(v) is not int for v in (start,end)):
            raise ValueError("invalid chapter title or time")
        if not last<=start<end<=MAX_TIME_US:raise ValueError("approved chapters must be ordered nonoverlapping ranges")
        result.append((title,Fraction(start,1000000),Fraction(end,1000000)));last=end
    return result

def actual(data):
    rows=data.get("chapters")
    if type(rows) is not list or len(rows)>MAX_CHAPTERS:raise ValueError("invalid probe roster")
    output=[]
    for row in rows:
        a,b=row.get("start"),row.get("end");rate=row.get("time_base")
        if any(type(x) is not int for x in (a,b)) or type(rate) is not str or len(rate)>40:
            raise ValueError("literal integer ticks and rational time base required")
        num,den=rate.split("/")
        if not(num.isascii() and den.isascii() and num.isdecimal() and den.isdecimal()):raise ValueError("invalid time base")
        if int(den)==0:raise ValueError("zero time-base denominator")
        scale=Fraction(int(num),int(den))
        if scale<=0 or not 0<=a*scale<b*scale<=Fraction(MAX_TIME_US,1000000):raise ValueError("invalid native chapter interval")
        tags=row.get("tags",{});title=tags.get("title")
        if title is not None and (type(title) is not str or len(title)>4096):raise ValueError("invalid native title")
        output.append((title,a*scale,b*scale))
    return output

def review(approved,observed):
    a,b=plan(approved),actual(observed)
    changed=[]
    for i,(expected,got) in enumerate(zip(a,b)):
        fields=[k for k,x,y in zip(("title","start","end"),expected,got) if x!=y]
        if fields:changed.append({"index":i,"fields":fields})
    return {"approved_chapters":len(a),"observed_chapters":len(b),"different":changed,
            "count_matches":len(a)==len(b),"matched":len(a)==len(b) and not changed}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("media",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args(argv)
    try:
        with a.approved.open("rb") as f:raw=f.read(4*1024*1024+1)
        if len(raw)>4*1024*1024 or hashlib.sha256(raw).hexdigest()!=a.require_approved_sha256:
            raise ValueError("approval pin or size")
        path=a.media.resolve(strict=True)
        if path.suffix.lower() not in (".m4b",".m4a",".mp4") or not path.is_file() or path.stat().st_size>MAX_BYTES:
            raise ValueError("bounded trusted local MPEG-4 file required")
        r=subprocess.run(["ffprobe","-v","error","-f","mov","-protocol_whitelist","file","-show_chapters","-of","json","-i",str(path)],capture_output=True,timeout=20,check=True)
        if len(r.stdout)>4*1024*1024:raise ValueError("probe output cap")
        result=review(json.loads(raw),json.loads(r.stdout))
    except Exception as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(result,sort_keys=True));return 0 if result["matched"] else 1
if __name__=="__main__":raise SystemExit(main())
