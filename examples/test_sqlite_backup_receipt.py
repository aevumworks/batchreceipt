import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from sqlite_backup_receipt import roster,review


class BackupReceipt(unittest.TestCase):
    def test_cli_pinned_roster_and_readonly(self):
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder);p=d/"roster.json";b=d/"db.sqlite"
            p.write_text(json.dumps({"records":[[2,"测试"],[1,"first"]]}),encoding="utf-8")
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            con=sqlite3.connect(b)
            con.execute("CREATE TABLE records(id INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
            con.executemany("INSERT INTO records VALUES (?,?)",[(1,"first"),(2,"测试")])
            con.commit();con.close()
            script=Path(__file__).with_name("sqlite_backup_receipt.py")
            cmd=[sys.executable,"-I","-S",str(script),str(p),str(b),"--roster-sha256",pin]
            saved=b.read_bytes()
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertEqual(b.read_bytes(),saved)
            self.assertEqual(subprocess.run(cmd[:-1]+["0"*64],capture_output=True).returncode,2)
            (d/"db.sqlite-wal").touch()
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)
            (d/"db.sqlite-wal").unlink()
            con=sqlite3.connect(b);con.execute("UPDATE records SET payload='old' WHERE id=2")
            con.commit();con.close()
            r=subprocess.run(cmd,capture_output=True)
            self.assertEqual(r.returncode,1);self.assertEqual(json.loads(r.stdout)["changed"],1)
            with self.assertRaises(ValueError):roster(b'{"records":[[1,"x"],[1,"y"]]}')

    def test_portable_fixed_fixtures(self):
        from zipfile import ZipFile
        root=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory() as folder:
            d=Path(folder)
            with ZipFile(root/"sqlite-backup-kit.zip") as z:
                self.assertEqual(z.read("sqlite_backup_receipt.py"),(root/"sqlite_backup_receipt.py").read_bytes())
                self.assertEqual(z.read("sqlite_backup_demo.py"),(root/"sqlite_backup_demo.py").read_bytes())
                z.extractall(d)
            proc=subprocess.run([sys.executable,"-I","-S",str(d/"sqlite_backup_demo.py")],capture_output=True)
            self.assertEqual(proc.returncode,0,proc.stderr)
            rows=json.loads(proc.stdout)
            self.assertEqual(len(rows),4)
            self.assertTrue(all(r["integrity_ok"] and r["actual_rows"]==2 for r in rows))
            self.assertEqual([r["accepted"] for r in rows],[False,True,False,True])
