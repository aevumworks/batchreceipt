"""Controlled concurrent SQLite backup: pinned read transaction vs unpinned."""
from contextlib import closing
from pathlib import Path
import itertools
import json
import sqlite3
import tempfile
from sqlite_backup_receipt import review

def case(page_size,step,operation,pinned):
    before={i:f"old-{i}-"+("x"*1024) for i in range(64)}
    after=dict(before)
    if operation=="update":after[0]="new"
    elif operation=="delete":del after[0]
    elif operation=="insert":after[64]="new"
    elif operation=="swap":after[0],after[1]=after[1],after[0]
    else:raise ValueError(operation)
    with tempfile.TemporaryDirectory() as folder:
        source=Path(folder)/"source.db";destination=Path(folder)/"output.db"
        with closing(sqlite3.connect(source)) as writer:
            writer.execute(f"PRAGMA page_size={page_size}")
            assert writer.execute("PRAGMA journal_mode=WAL").fetchone()==("wal",)
            writer.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,payload TEXT)")
            writer.executemany("INSERT INTO records VALUES (?,?)",before.items());writer.commit()
            with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as reader,closing(sqlite3.connect(destination)) as out:
                if pinned:
                    reader.execute("BEGIN")
                    assert dict(reader.execute("SELECT id,payload FROM records"))==before
                callbacks=0;committed=False
                def progress(status,remaining,total):
                    nonlocal callbacks,committed
                    callbacks+=1
                    if callbacks>10000:raise RuntimeError("backup budget")
                    if not committed:
                        assert status==sqlite3.SQLITE_OK and remaining>0
                        if operation=="update":writer.execute("UPDATE records SET payload=? WHERE id=0",(after[0],))
                        elif operation=="delete":writer.execute("DELETE FROM records WHERE id=0")
                        elif operation=="insert":writer.execute("INSERT INTO records VALUES (?,?)",(64,after[64]))
                        else:writer.executemany("UPDATE records SET payload=? WHERE id=?",[(after[i],i) for i in (0,1)])
                        writer.commit();committed=True
                reader.backup(out,pages=step,progress=progress,sleep=.001)
                assert committed
            assert dict(writer.execute("SELECT id,payload FROM records"))==after
        old=review(destination,before);new=review(destination,after)
        assert old["integrity_ok"] and new["integrity_ok"]
        assert old["accepted"]==pinned and new["accepted"]!=pinned
        return dict(page_size=page_size,step=step,operation=operation,pinned=pinned,callbacks=callbacks,before_receipt=old,after_receipt=new)

def replay():
    return dict(sqlite=sqlite3.sqlite_version,cases=[case(*args) for args in itertools.product((512,1024,4096),(1,2,4),("update","delete","insert","swap"),(False,True))])

if __name__=="__main__":print(json.dumps(replay(),indent=2))
