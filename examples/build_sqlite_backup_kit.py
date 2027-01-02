"""Build a ZIP of actual synthetic SQLite backups and their approved rosters."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from zipfile import ZIP_DEFLATED,ZipFile,ZipInfo

ROOT=Path(__file__).resolve().parent


def encoded(obj):
    return (json.dumps(obj,ensure_ascii=True,indent=2,sort_keys=True)+"\n").encode("ascii")


def build(output):
    files={name:(ROOT/name).read_bytes() for name in ("sqlite_backup_receipt.py","sqlite_backup_demo.py")}
    files["LICENSE"]=(ROOT.parent/"LICENSE").read_bytes()
    cases=[]
    for name,statement,approved,stale in (
        ("update","UPDATE records SET payload='new' WHERE id=1",
         [[1,"new"],[2,"保留"]],dict(missing=0,extra=0,changed=1)),
        ("replace","DELETE FROM records WHERE id=1; INSERT INTO records VALUES (3,'replacement')",
         [[2,"保留"],[3,"replacement"]],dict(missing=1,extra=1,changed=0)),
    ):
        roster=name+"-approved.json";files[roster]=encoded({"records":approved})
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            source=d/"source.db";main=d/"stale.db";backup=d/"correct.db"
            with closing(sqlite3.connect(source)) as con:
                con.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
                con.executemany("INSERT INTO records VALUES (?,?)",[(1,"old"),(2,"保留")])
                con.commit()
                if con.execute("PRAGMA journal_mode=WAL").fetchone()[0]!="wal":raise ValueError("WAL unavailable")
                con.execute("PRAGMA wal_autocheckpoint=0");con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                con.executescript(statement);con.commit()
                if [list(r) for r in con.execute("SELECT id,payload FROM records ORDER BY id")]!=approved:
                    raise ValueError("fixture source")
                if Path(str(source)+"-wal").stat().st_size==0:raise ValueError("no WAL")
                shutil.copyfile(source,main)
                with closing(sqlite3.connect(backup)) as dst:con.backup(dst)
                for kind,path,exit_code,diffs in (
                    ("stale",main,1,stale),("correct",backup,0,dict(missing=0,extra=0,changed=0)),
                ):
                    artifact=name+"-"+kind+".db";files[artifact]=path.read_bytes()
                    report=dict(accepted=exit_code==0,integrity_ok=True,expected_rows=2,actual_rows=2,**diffs)
                    cases.append(dict(roster=roster,artifact=artifact,exit=exit_code,report=report))
    files["README.txt"]=b"""SQLite backup receipt demo (Python 3.10+ standard library only).
Extract and run: python -I -S sqlite_backup_demo.py
Four actual SQLite database files from invented records: two stale copies
and two native online backups. All have two rows and pass integrity_check.
The pinned approved roster detects stale data or wrong ownership.
No live databases, no repair; only the fixed records-table profile.
The fixture files were generated using SQLite; byte-for-byte regeneration
may vary by SQLite version. The bundled manifest pins these exact files.
"""
    files["manifest.json"]=encoded(dict(sqlite=sqlite3.sqlite_version,cases=cases,
             sha256={name:hashlib.sha256(data).hexdigest() for name,data in sorted(files.items())}))
    with ZipFile(output,"w",compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,date_time=(1980,1,1,0,0,0));info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=9)


if __name__=="__main__":
    build(Path(sys.argv[1]))
