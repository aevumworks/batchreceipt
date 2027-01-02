import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from examples.restore_file_receipt import load_plan, review

def row(path,data,group,mtime=None):
    return {"path":path,"sha256":hashlib.sha256(data).hexdigest(),"link_group":group,"mtime_ns":mtime}

class RestoreTest(unittest.TestCase):
    def test_bytes_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"a").write_bytes(b"old")
            plan=[row("a",b"new","a"),row("b",b"old","b")]
            self.assertEqual(review(root,plan)["files"],[{"path":"a","reasons":["content"]},{"path":"b","reasons":["missing"]}])
    def test_link_groups_and_mtime(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"a";b=root/"b"
            a.write_bytes(b"x");b.write_bytes(b"x")
            mtime=a.stat().st_mtime_ns
            plan=[row("a",b"x","same",mtime),row("b",b"x","same")]
            self.assertEqual(review(root,plan)["files"][1]["reasons"],["group-split"])
            # Only the test-owned file is removed to construct a new fixture.
            b.unlink();os.link(a,b)
            self.assertTrue(review(root,plan)["matched"])
            plan[1]["link_group"]="independent"
            self.assertEqual(review(root,plan)["files"][1]["reasons"],["group-merged"])
            plan[0]["mtime_ns"]=mtime+1000000000
            self.assertEqual(review(root,plan)["files"][0]["reasons"],["mtime"])
    def test_plan_rejects_bad_path_and_pin(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"plan"
            for name in ("../outside","a//b","a/../b","/absolute","C:drive","a\\b"):
                raw=json.dumps([row(name,b"x","x")]).encode();p.write_bytes(raw)
                with self.assertRaises(ValueError):
                    load_plan(p,hashlib.sha256(raw).hexdigest())
            raw=json.dumps([row("a",b"x","x")]).encode();p.write_bytes(raw)
            self.assertEqual(load_plan(p,hashlib.sha256(raw).hexdigest())[0]["path"],"a")
            with self.assertRaises(ValueError):
                load_plan(p,"0"*64)
    def test_reject_nonregular_final(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"a").mkdir()
            with self.assertRaises(ValueError):
                review(root,[row("a",b"x","x")])
if __name__=="__main__":
    unittest.main()
