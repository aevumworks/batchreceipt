import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from examples.restore_reconcile import reconcile

class ReconcileTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.roots={name:self.root/name for name in ("local","snapshot")}
        for root in self.roots.values():
            root.mkdir()
        self.dst=self.root/"new"

    def make(self,source,name,data,group,mtime=1577934245000000000):
        p=self.roots[source]/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
        os.utime(p,ns=(mtime,mtime))
        return {"source":source,"path":name,"sha256":hashlib.sha256(data).hexdigest(),"mtime_ns":p.stat().st_mtime_ns,"link_group":group}

    def test_fresh_mixed_tree(self):
        rows=[self.make("local","a",b"x","local"),self.make("snapshot","b",b"y","saved"),self.make("snapshot","nested/c",b"y","saved")]
        self.assertTrue(reconcile(self.roots,rows,self.dst)["matched"])
        self.assertTrue(os.path.samefile(self.dst/"b",self.dst/"nested/c"))
        self.assertFalse(os.path.samefile(self.dst/"b",self.roots["snapshot"]/"b"))
        self.assertFalse(os.path.samefile(self.dst/"a",self.dst/"b"))
        with self.assertRaises(FileExistsError):
            reconcile(self.roots,rows,self.dst)
        self.assertEqual((self.dst/"a").read_bytes(),b"x")
        self.assertEqual((self.roots["local"]/"a").read_bytes(),b"x")

    def test_incompatible_groups_refused(self):
        for plan in (
            [self.make("local","a",b"x","g"),self.make("snapshot","b",b"y","g")],
            [self.make("local","later-a",b"x","g"),self.make("snapshot","later-b",b"x","g",1749283750000000000)],
            [self.make("local","prefix",b"x","g"),self.make("snapshot","prefix/b",b"x","other")],
        ):
            with self.assertRaises(ValueError):
                reconcile(self.roots,plan,self.dst)
            self.assertFalse(self.dst.exists())

    def test_pins_and_nonexistent_sources(self):
        row=self.make("local","a",b"x","a")
        for bad in ({**row,"sha256":"0"*64},{**row,"mtime_ns":row["mtime_ns"]+1},{**row,"path":"../outside"},{**row,"source":"unapproved"}):
            with self.assertRaises(ValueError):
                reconcile(self.roots,[bad],self.dst)
            self.assertFalse(self.dst.exists())
        with self.assertRaises(FileNotFoundError):
            reconcile(self.roots,[{**row,"path":"missing"}],self.dst)
        self.assertFalse(self.dst.exists())

    def test_reject_output_inside_source(self):
        row=self.make("local","a",b"x","a")
        with self.assertRaises(ValueError):
            reconcile(self.roots,[row],self.roots["local"]/"new")
        self.assertFalse((self.roots["local"]/"new").exists())
if __name__=="__main__":
    unittest.main()
