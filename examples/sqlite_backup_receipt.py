"""Review a bounded, standalone SQLite records export against a pinned roster."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile

MAX_DB=32*1024*1024
MAX_ROSTER=4*1024*1024
MAX_ROWS=100000


def read(path, cap):
    if path.is_symlink() or not path.is_file():raise ValueError("regular file required")
    with path.open("rb") as f:raw=f.read(cap+1)
    if len(raw)>cap:raise ValueError("size budget")
    return raw


def standalone(path):
    for suffix in ("-wal","-shm","-journal"):
        p=Path(str(path)+suffix)
        if p.exists() or p.is_symlink():raise ValueError("sidecar present")
    return read(path,MAX_DB)


def roster(raw):
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError("duplicate key")
            d[k]=v
        return d
    obj=json.loads(raw,object_pairs_hook=unique)
    if type(obj) is not dict or set(obj)!={"records"} or type(obj["records"]) is not list or len(obj["records"])>MAX_ROWS:
        raise ValueError("records roster")
    expected={}
    for row in obj["records"]:
        if type(row) is not list or len(row)!=2:raise ValueError("record shape")
        i,payload=row
        if type(i) is not int or not -(1<<63)<=i<(1<<63) or i in expected or type(payload) is not str:
            raise ValueError("record identity or payload")
        payload.encode("utf-8")
        expected[i]=payload
    return expected


def review(path,expected):
    path=Path(path)
    raw=standalone(path)
    with tempfile.TemporaryDirectory() as folder:
        frozen=Path(folder)/"artifact.db";frozen.write_bytes(raw)
        with closing(sqlite3.connect(frozen.as_uri()+"?mode=ro&immutable=1",uri=True)) as con:
            con.execute("PRAGMA trusted_schema=OFF")
            con.execute("PRAGMA query_only=ON")
            budget=10000
            def progress():
                nonlocal budget
                budget-=1
                return int(budget<=0)
            con.set_progress_handler(progress,1000)
            table=con.execute("SELECT type,sql FROM sqlite_master WHERE name='records'").fetchone()
            if not table or table[0]!="table" or not table[1] or not table[1].upper().startswith("CREATE TABLE "):
                raise ValueError("ordinary records table required")
            cols=con.execute("PRAGMA table_info(records)").fetchall()
            if [(r[1],r[2].upper(),r[5]) for r in cols] != [("id","INTEGER",1),("payload","TEXT",0)]:
                raise ValueError("unsupported table profile")
            healthy=con.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
            actual={}
            for i,payload in con.execute("SELECT id,payload FROM records"):
                if len(actual)>=MAX_ROWS or type(i) is not int or type(payload) is not str or i in actual:
                    raise ValueError("invalid records")
                actual[i]=payload
    if standalone(path)!=raw:raise ValueError("artifact changed")
    missing=len(expected.keys()-actual.keys());extra=len(actual.keys()-expected.keys())
    changed=sum(expected[k]!=actual[k] for k in expected.keys()&actual.keys())
    return dict(accepted=healthy and not (missing or extra or changed),integrity_ok=healthy,
                expected_rows=len(expected),actual_rows=len(actual),missing=missing,extra=extra,changed=changed)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("roster");p.add_argument("artifact");p.add_argument("--roster-sha256",required=True)
    a=p.parse_args()
    try:
        raw=read(Path(a.roster),MAX_ROSTER)
        if hashlib.sha256(raw).hexdigest()!=a.roster_sha256:raise ValueError("roster pin")
        result=review(a.artifact,roster(raw))
        if read(Path(a.roster),MAX_ROSTER)!=raw:raise ValueError("roster changed")
    except (ValueError,TypeError,OSError,sqlite3.Error,RecursionError,UnicodeError):
        print(json.dumps({"accepted":False,"error":"invalid or unavailable evidence"}));return 2
    print(json.dumps(result,sort_keys=True));return int(not result["accepted"])


if __name__=="__main__":
    raise SystemExit(main())
