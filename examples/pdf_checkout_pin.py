"""Read-only audit of tracked PDF and pinned heading JSON checkout bytes.

Run in a trusted clean Git checkout. Only writes temporary checkout files.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def git(*args):
    return subprocess.check_output(["git",*args])


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def audit():
    root=Path(git("rev-parse","--show-toplevel").decode().strip())
    if root != Path.cwd().resolve():
        raise ValueError("run at repository root")
    paths=git("ls-files","-z","--","*.pdf","examples/pdf-heading-demo/*.json").split(b"\0")
    names=sorted(set(x.decode("utf-8") for x in paths if x))
    if not names:
        raise ValueError("no PDF checkout files")
    original={name:digest(git("show",":"+name)) for name in names}
    rows=[]
    with tempfile.TemporaryDirectory() as work:
        for mode in ("false","true","input"):
            p=Path(work)/mode
            p.mkdir()
            git("-c",f"core.autocrlf={mode}","checkout-index",f"--prefix={p.as_posix()}/","--",*names)
            for name in names:
                path=p/name
                actual=digest(path.read_bytes())
                rows.append(dict(mode=mode,path=name,expected=original[name],actual=actual,accepted=actual==original[name]))
    return rows


if __name__=="__main__":
    rows=audit()
    print(json.dumps({"accepted":all(r["accepted"] for r in rows),"rows":rows},sort_keys=True,indent=2))
    raise SystemExit(int(not all(r["accepted"] for r in rows)))
