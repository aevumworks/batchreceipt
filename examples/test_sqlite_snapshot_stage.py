import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
import tempfile
import unittest
from sqlite_snapshot_stage import stage
from sqlite_snapshot_backup_replay import replay
from sqlite_backup_receipt import review

class SQLiteSnapshotStage(unittest.TestCase):
    def test_native_replay(self):
        d=replay()
        self.assertEqual(len(d["cases"]),72)
        self.assertEqual(sum(r["before_receipt"]["accepted"] for r in d["cases"]),36)
        self.assertTrue(all(r["before_receipt"]["integrity_ok"] for r in d["cases"]))
    def test_pinned_stage_with_concurrent_commit(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);src=p/"source.db";out=p/"copy.db";approval=p/"approved.json"
            before={1:"a",2:"b"}
            raw=json.dumps({"records":list(before.items())}).encode();approval.write_bytes(raw)
            sha=hashlib.sha256(raw).hexdigest()
            with closing(sqlite3.connect(src)) as writer:
                writer.execute("PRAGMA journal_mode=WAL")
                writer.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,payload TEXT)")
                writer.executemany("INSERT INTO records VALUES (?,?)",before.items());writer.commit()
                def change():
                    writer.execute("UPDATE records SET payload='changed' WHERE id=1");writer.commit()
                self.assertTrue(stage(src,approval,sha,out,after_pin=change)["accepted"])
                self.assertEqual(writer.execute("SELECT payload FROM records WHERE id=1").fetchone(),("changed",))
                self.assertTrue(review(out,before)["accepted"])
                race=p/"race.db"
                current=json.dumps({"records":[[1,"changed"],[2,"b"]]}).encode()
                approval.write_bytes(current)
                def alter_approval():approval.write_bytes(raw)
                with self.assertRaisesRegex(ValueError,"approval changed"):
                    stage(src,approval,hashlib.sha256(current).hexdigest(),race,after_pin=alter_approval)
                self.assertFalse(race.exists())
                saved=out.read_bytes()
                with self.assertRaises(ValueError):stage(src,approval,sha,out)
                self.assertEqual(out.read_bytes(),saved)
                for guess in (sha,"0"*64):
                    other=p/"other.db"
                    with self.assertRaises(ValueError):stage(src,approval,guess,other)
                    self.assertFalse(other.exists())

    def test_standalone_header_and_native_read_only_reopen(self):
        from sqlite_snapshot_journal_replay import replay
        data=replay()
        self.assertEqual(len(data["cases"]),12)
        self.assertEqual(sum(bool(c["during"]) for c in data["cases"]),6)
        self.assertTrue(all(c["header"]==[1,1] and not c["during"] and not c["after"] for c in data["cases"] if c["normalized"]))

    def test_refuse_destination_sidecars_and_abort(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder);src=p/"source.db";out=p/"copy.db";approval=p/"approved.json"
            raw=json.dumps({"records":[[1,"a"]]}).encode();approval.write_bytes(raw)
            sha=hashlib.sha256(raw).hexdigest()
            with closing(sqlite3.connect(src)) as writer:
                writer.execute("PRAGMA journal_mode=WAL")
                writer.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,payload TEXT)")
                writer.execute("INSERT INTO records VALUES(1,'a')");writer.commit()
                for suffix in ("-wal","-shm","-journal"):
                    sidecar=Path(str(out)+suffix)
                    sidecar.write_bytes(b"preexisting")
                    with self.assertRaisesRegex(ValueError,"sidecar"):
                        stage(src,approval,sha,out)
                    self.assertFalse(out.exists());self.assertEqual(sidecar.read_bytes(),b"preexisting")
                    sidecar.unlink()
                    def arrive():sidecar.write_bytes(b"arrived")
                    with self.assertRaisesRegex(ValueError,"sidecar"):
                        stage(src,approval,sha,out,after_pin=arrive)
                    self.assertFalse(out.exists());self.assertEqual(sidecar.read_bytes(),b"arrived")
                    sidecar.unlink()
                def abort():raise RuntimeError("cancelled fixture")
                with self.assertRaisesRegex(RuntimeError,"cancelled"):
                    stage(src,approval,sha,out,after_pin=abort)
                self.assertFalse(out.exists())
                def competing_output():out.write_bytes(b"other file")
                with self.assertRaises(ValueError):stage(src,approval,sha,out,after_pin=competing_output)
                self.assertEqual(out.read_bytes(),b"other file")
