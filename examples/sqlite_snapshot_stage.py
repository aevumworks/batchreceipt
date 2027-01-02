"""Stage a WAL records backup from an approved pinned read transaction."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time
from sqlite_backup_receipt import MAX_DB,MAX_ROSTER,MAX_ROWS,read,review,roster

def require_destination_absent(output):
    # The caller must own a quiescent destination directory.
    for suffix in ("","-wal","-shm","-journal"):
        path=Path(str(output)+suffix)
        if path.exists() or path.is_symlink():
            raise ValueError("output or adjacent sidecar already exists")

def stage(source,approval,approval_sha,output,*,after_pin=None):
    source=Path(source);output=Path(output)
    if not source.is_file() or source.is_symlink() or source.resolve()==output.resolve():
        raise ValueError("separate regular source required")
    require_destination_absent(output)
    manifest=read(Path(approval),MAX_ROSTER)
    if hashlib.sha256(manifest).hexdigest()!=approval_sha:raise ValueError("roster pin")
    expected=roster(manifest)
    deadline=time.monotonic()+10
    def budget():
        return int(time.monotonic()>deadline)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        candidate=Path(folder)/"copy.db"
        with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True,timeout=.1)) as src:
            src.execute("PRAGMA trusted_schema=OFF");src.execute("PRAGMA query_only=ON")
            src.set_progress_handler(budget,1000)
            if src.execute("PRAGMA journal_mode").fetchone()!=("wal",):raise ValueError("WAL source required")
            src.execute("BEGIN")
            size=src.execute("PRAGMA page_size").fetchone()[0]*src.execute("PRAGMA page_count").fetchone()[0]
            if size>MAX_DB:raise ValueError("source size budget")
            table=src.execute("SELECT type,sql FROM sqlite_master WHERE name='records'").fetchone()
            if not table or table[0]!="table" or not table[1] or not table[1].upper().startswith("CREATE TABLE "):
                raise ValueError("ordinary records table required")
            cols=src.execute("PRAGMA table_info(records)").fetchall()
            if [(r[1],r[2].upper(),r[5]) for r in cols] != [("id","INTEGER",1),("payload","TEXT",0)]:
                raise ValueError("unsupported table profile")
            count=0
            for i,payload in src.execute("SELECT id,payload FROM records"):
                count+=1
                if count>MAX_ROWS or type(i) is not int or type(payload) is not str or i not in expected or expected[i]!=payload:
                    raise ValueError("approved roster differs")
            if count!=len(expected):raise ValueError("approved roster differs")
            if after_pin:after_pin()
            def progress(status,remaining,total):
                if budget() or total*src_page_size>MAX_DB:raise ValueError("backup budget")
            src_page_size=src.execute("PRAGMA page_size").fetchone()[0]
            with closing(sqlite3.connect(candidate,timeout=.1)) as dst:
                src.backup(dst,pages=8,progress=progress,sleep=.01)
        # A native backup can retain the source WAL header, even without
        # sidecars. Normalize only the private copy for standalone delivery.
        with closing(sqlite3.connect(candidate,timeout=.1)) as private:
            if private.execute("PRAGMA journal_mode=DELETE").fetchone()!=("delete",):
                raise ValueError("candidate journal mode")
        receipt=review(candidate,expected)
        if not receipt["accepted"]:raise ValueError("candidate differs")
        if read(Path(approval),MAX_ROSTER)!=manifest:raise ValueError("approval changed")
        # Same-filesystem exclusive publication, never replace an existing file.
        require_destination_absent(output)
        os.link(candidate,output)
    return receipt

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("approval",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--roster-sha256",required=True)
    a=p.parse_args()
    try:print(json.dumps(stage(a.source,a.approval,a.roster_sha256,a.output)));return 0
    except (OSError,ValueError,sqlite3.Error) as e:
        print(json.dumps({"accepted":False,"error":str(e)}));return 1
if __name__=="__main__":raise SystemExit(main())
