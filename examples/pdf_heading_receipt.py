"""Compare caller-approved ordered text lines without joining line boundaries."""
import argparse, hashlib, json
from pathlib import Path

def accepted(lines, actual):
    if not isinstance(lines,list) or not all(isinstance(x,str) and x and "\n" not in x and "\r" not in x for x in lines):
        raise ValueError("expected nonempty explicit lines")
    return lines == actual.splitlines()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("plan")
    p.add_argument("text")
    p.add_argument("--sha256",required=True)
    a=p.parse_args()
    raw=Path(a.plan).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.sha256: raise ValueError("plan hash mismatch")
    result=accepted(json.loads(raw),Path(a.text).read_text(encoding="utf-8"))
    print(json.dumps({"accepted":result}))
    return int(not result)

if __name__=="__main__": raise SystemExit(main())
