"""Native WAL backup header and sidecar behavior on controlled read-only reopen."""
import hashlib
import itertools
import json
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from sqlite_backup_receipt import review
from sqlite_snapshot_stage import stage

def sidecars(path):
    return [suffix for suffix in ("-wal","-shm","-journal") if Path(str(path)+suffix).exists()]

def readonly_reopen(path,records):
    if os.name!="posix" or os.geteuid()==0:return None
    folder=path.parent/"read-only";folder.mkdir()
    copy=folder/"backup.db";copy.write_bytes(path.read_bytes())
    copy.chmod(0o444);folder.chmod(0o555)
    try:
        if os.access(folder,os.W_OK):return None
        try:
            with closing(sqlite3.connect(copy.as_uri()+"?mode=ro",uri=True)) as con:
                assert dict(con.execute("SELECT id,payload FROM records"))==records
            return {"readable":True,"sidecars":sidecars(copy)}
        except sqlite3.OperationalError as exc:
            return {"readable":False,"message":str(exc),"sidecars":sidecars(copy)}
    finally:
        folder.chmod(0o755);copy.chmod(0o644)

def case(page_size,rows,normalized):
    with tempfile.TemporaryDirectory() as folder:
        p=Path(folder);src=p/"source.db";out=p/"output.db";approval=p/"roster.json"
        records={i:"data-"+str(i)+"x"*400 for i in range(rows)}
        raw=json.dumps({"records":list(records.items())}).encode();approval.write_bytes(raw)
        with closing(sqlite3.connect(src)) as writer:
            writer.execute(f"PRAGMA page_size={page_size}")
            assert writer.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",)
            writer.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,payload TEXT)")
            writer.executemany("INSERT INTO records VALUES (?,?)",records.items());writer.commit()
            if normalized:
                assert stage(src,approval,hashlib.sha256(raw).hexdigest(),out)["accepted"]
            else:
                with closing(sqlite3.connect(out)) as dest:writer.backup(dest)
            assert writer.execute("PRAGMA journal_mode").fetchone()==("wal",)
            assert dict(writer.execute("SELECT id,payload FROM records"))==records
        assert review(out,records)["accepted"]
        header=list(out.read_bytes()[18:20])
        readonly=readonly_reopen(out,records)
        before=sidecars(out)
        with closing(sqlite3.connect(out.as_uri()+"?mode=ro",uri=True)) as con:
            assert dict(con.execute("SELECT id,payload FROM records"))==records
            mode=con.execute("PRAGMA journal_mode").fetchone()[0]
            during=sidecars(out)
        after=sidecars(out)
        assert header==([1,1] if normalized else [2,2])
        assert not before
        assert mode==("delete" if normalized else "wal")
        assert during==([] if normalized else ["-wal","-shm"])
        if readonly is not None:assert readonly["readable"]==normalized
        return dict(readonly_directory=readonly,page_size=page_size,rows=rows,normalized=normalized,header=header,mode=mode,before=before,during=during,after=after)

def replay():
    return dict(sqlite=sqlite3.sqlite_version,cases=[case(*args) for args in itertools.product((512,1024,4096),(3,64),(False,True))])
if __name__=="__main__":print(json.dumps(replay(),indent=2))
