"""Run the bundled SQLite backup receipt against fixed real-file fixtures."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parent


def run():
    manifest=json.loads((ROOT/"manifest.json").read_bytes())
    for name,digest in manifest["sha256"].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest()!=digest:
            raise ValueError("fixture hash mismatch")
    results=[]
    for case in manifest["cases"]:
        p=ROOT/case["roster"];b=ROOT/case["artifact"]
        args=[sys.executable,"-I","-S",str(ROOT/"sqlite_backup_receipt.py"),str(p),str(b),
              "--roster-sha256",manifest["sha256"][case["roster"]]]
        proc=subprocess.run(args,capture_output=True,check=False)
        report=json.loads(proc.stdout)
        if proc.returncode!=case["exit"] or report!=case["report"]:
            raise ValueError("receipt mismatch")
        if hashlib.sha256(b.read_bytes()).hexdigest()!=manifest["sha256"][case["artifact"]]:
            raise ValueError("artifact changed")
        results.append(dict(artifact=case["artifact"],**report))
    return results


if __name__=="__main__":
    print(json.dumps(run(),indent=2))
