"""Reproduce documented SQLite WAL copy pitfalls with fictional local databases."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
from sqlite_backup_receipt import review


def inspect(path):
    # Only private, quiescent fixture copies, never a live application's database.
    with closing(sqlite3.connect(path)) as con:
        integrity=con.execute("PRAGMA integrity_check").fetchall()
        rows=con.execute("SELECT id,payload FROM records ORDER BY id").fetchall()
    return {"integrity":integrity==[("ok",)],"rows":[list(r) for r in rows]}


def run():
    results=[]
    for page in (1024,4096,8192):
        for operation in ("insert","update","delete","replace"):
            for count in (4,32):
                with tempfile.TemporaryDirectory() as folder:
                    d=Path(folder);source=d/"source.db";raw=d/"raw.db";backup=d/"backup.db"
                    with closing(sqlite3.connect(source)) as con:
                        con.execute(f"PRAGMA page_size={page}")
                        con.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
                        original=[(i,f"old-{i}") for i in range(count)]
                        con.executemany("INSERT INTO records VALUES (?,?)",original);con.commit()
                        assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0]=="wal"
                        con.execute("PRAGMA wal_autocheckpoint=0")
                        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                        if operation=="insert":
                            con.execute("INSERT INTO records VALUES (?,?)",(count,"new"))
                            expected=original+[(count,"new")]
                        elif operation=="update":
                            con.execute("UPDATE records SET payload='updated' WHERE id=0")
                            expected=[(0,"updated")]+original[1:]
                        elif operation=="delete":
                            con.execute("DELETE FROM records WHERE id=0")
                            expected=original[1:]
                        else:
                            con.execute("DELETE FROM records WHERE id=0")
                            con.execute("INSERT INTO records VALUES (?,?)",(count,"replacement"))
                            expected=original[1:]+[(count,"replacement")]
                        con.commit()
                        assert Path(str(source)+"-wal").stat().st_size>0
                        # No other writer or background checkpoints; deliberately omit WAL.
                        shutil.copyfile(source,raw)
                        with closing(sqlite3.connect(backup)) as target:
                            con.backup(target)
                        # Verify expected data is actually committed.
                        current=con.execute("SELECT id,payload FROM records ORDER BY id").fetchall()
                        assert current==expected
                        a,b=inspect(raw),inspect(backup)
                        expected=[list(r) for r in expected]
                        roster=dict(expected)
                        ra,rb=review(raw,roster),review(backup,roster)
                        results.append(dict(raw_receipt=ra["accepted"],backup_receipt=rb["accepted"],page=page,operation=operation,count=count,
                                            raw_integrity=a["integrity"],backup_integrity=b["integrity"],
                                            raw_count_match=len(a["rows"])==len(expected),
                                            raw_rows_match=a["rows"]==expected,
                                            backup_rows_match=b["rows"]==expected))
    return results


if __name__=="__main__":
    print(json.dumps({"sqlite":sqlite3.sqlite_version,"cases":run()},indent=2))
