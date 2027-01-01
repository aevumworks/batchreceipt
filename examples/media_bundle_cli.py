"""Portable, read-only media bundle review. No network or rename operations."""
import argparse
import json
from pathlib import Path
import sys
from .episode_bundle_preflight import compare, inventory

def show(result,as_json):
    if as_json:
        print(json.dumps(result,ensure_ascii=False,sort_keys=True))
        return
    print(("PASS" if result["matched"] else "REVIEW")+
          f" | {result['video_count']} videos | {result['sidecar_count']} external tracks")
    issues=[r for r in result["videos"]+result["sidecars"] if r["issues"]]
    for row in issues[:20]:
        print("  "+row["path"]+" : "+", ".join(row["issues"]))
        if "candidate" in row:print("    Candidate only: "+row["candidate"])
    if len(issues)>20:print(f"  {len(issues)-20} additional rows; use --json for the full report.")
    if result["unassessed_entries"]:print(f"  {len(result['unassessed_entries'])} unassessed entries; use --json for names.")
    print("No files renamed or read for media contents.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    scan=sub.add_parser("scan",help="review one explicitly selected library root")
    scan.add_argument("root",type=Path);scan.add_argument("--json",action="store_true")
    demo=sub.add_parser("demo",help="invented path-only demonstration; no disk scan")
    demo.add_argument("--json",action="store_true")
    a=p.parse_args()
    if hasattr(sys.stdout,"reconfigure"):sys.stdout.reconfigure(encoding="utf-8",errors="backslashreplace")
    if a.command=="demo":
        bad=["Demo/Season 05/Season 05, Episode 01 One.mkv","Demo/Season 05/Season 05, Episode 01 One.zh.forced.srt"]
        good=["Demo/Season 05/S05E01 One.mkv","Demo/Season 05/S05E01 One.zh.forced.srt"]
        first,last=compare(bad,bad),compare(good,good)
        if first["matched"] or not last["matched"]:raise RuntimeError("demo invariant")
        if a.json:print(json.dumps({"invented_demo":True,"before":first,"candidate_roster":last},ensure_ascii=False,sort_keys=True))
        else:
            print("INVENTED DEMO — no disk scan")
            show(first,False);print("Coordinated candidate roster:");show(last,False)
        return 0
    try:
        result=compare(*inventory(a.root))
    except (ValueError,OSError,UnicodeError):
        p.exit(2,"Media inventory unavailable\n")
    show(result,a.json)
    return int(not result["matched"])
if __name__=="__main__":raise SystemExit(main())
