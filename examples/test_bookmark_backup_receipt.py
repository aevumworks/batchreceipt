import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from examples.bookmark_backup_receipt import review

SCRIPT = Path(__file__).with_name("bookmark_backup_receipt.py")


def write_zip(path, members):
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, raw in members.items():
            z.writestr(name, raw)


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True).encode("utf-8")


def material():
    lists = [dict(id=f"list-{i}",name=f"Research {i}",description=None,
                  icon="📚",type="manual",query=None,parentId=None) for i in range(2)]
    rows, files = [], {}
    for i in range(8):
        for kind in ("link","text"):
            content = {"type":kind, **({"url":f"https://example.invalid/{i}"}
                                       if kind=="link" else {"text":f"Note text-{i}"})}
            rows.append(dict(createdAt=1700000000+i,title=f"Approved {kind}-{i}",
                             tags=[f"tag-{i}"],lists=[f"list-{i%2}"],content=content,
                             note=f"Note {kind}-{i}" if i%2 else None,archived=bool(i%2)))
        files[f"captured/link-{i}.html"] = f"<p>Fictional capture {i}</p>".encode()
        files[f"uploaded/asset-{i}.txt"] = f"Fictional original {i}".encode()
    plan = dict(lists=lists,bookmarks=rows,
                evidence={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
    return plan, files


class BookmarkBackup(unittest.TestCase):
    def test_native_metadata_capture_and_scope(self):
        # A small fictional actual tagged-exporter mapper result is checked against
        # independently constructed expected values; worker ZIP structure is mirrored.
        path=Path(__file__).with_name("bookmark-backup-metadata-observed.json")
        data=json.loads(path.read_bytes())
        plan,files=material()
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);meta=d/"meta.zip";objects=d/"objects.zip"
            write_zip(meta,{"karakeep-backup-demo.json":canonical(data)})
            write_zip(objects,files)
            r=review(plan,meta)
            self.assertTrue(r["metadata_accepted"])
            self.assertFalse(r["approved_scope_accepted"])
            self.assertEqual(r["missing_evidence"],16)
            self.assertTrue(review(plan,meta,objects)["approved_scope_accepted"])
            self.assertTrue(review(dict(plan,evidence={}),meta)["approved_scope_accepted"])
            # Equal size/member count is not identity.
            wrong=files.copy()
            names=list(wrong)
            wrong[names[0]],wrong[names[2]]=wrong[names[2]],wrong[names[0]]
            write_zip(objects,wrong)
            self.assertEqual(review(plan,meta,objects)["changed_evidence"],2)
            wrong=files.copy();wrong.pop(names[0]);wrong["unexpected.txt"]=b"new"
            write_zip(objects,wrong)
            r=review(plan,meta,objects)
            self.assertEqual((r["missing_evidence"],r["extra_evidence"]),(1,1))

    def test_metadata_wrong_and_cli(self):
        plan,files=material()
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);meta=d/"meta.zip";objects=d/"objects.zip";p=d/"plan.json"
            write_zip(objects,files);p.write_bytes(canonical(plan))
            pin=hashlib.sha256(p.read_bytes()).hexdigest()
            for variant in ("good","wrong-tag","duplicate","missing","wrong-list","wrong-parent"):
                data=json.loads(canonical({k:plan[k] for k in ("lists","bookmarks")}))
                if variant=="wrong-tag":data["bookmarks"][0]["tags"]=["wrong"]
                if variant=="duplicate":data["bookmarks"][1]=data["bookmarks"][0]
                if variant=="missing":data["bookmarks"].pop()
                if variant=="wrong-list":data["bookmarks"][0]["lists"]=["list-1"]
                if variant=="wrong-parent":data["lists"][0]["parentId"]="list-1"
                write_zip(meta,{"karakeep-backup-demo.json":canonical(data)})
                r=review(plan,meta,objects)
                self.assertEqual(r["approved_scope_accepted"],variant=="good")
                before={x:x.read_bytes() for x in (meta,objects,p)}
                cmd=[sys.executable,"-I","-S",str(SCRIPT),str(p),str(meta),"--plan-sha256",pin,"--evidence-zip",str(objects)]
                self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0 if variant=="good" else 1)
                self.assertEqual({x:x.read_bytes() for x in before},before)
            self.assertEqual(subprocess.run(cmd[:-3]+["0"*64,"--evidence-zip",str(objects)],capture_output=True).returncode,2)
            write_zip(meta,{"karakeep-backup-demo.json":b'{"lists":[],"lists":[],"bookmarks":[]}'})
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,2)

    def test_portable_kit(self):
        archive=SCRIPT.with_name("bookmark-backup-kit.zip")
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(),
                         "e40db9a69483910e69a55c90a59cf6123c494fa61e5865b86da3203f35e44af4")
        with tempfile.TemporaryDirectory() as directory, zipfile.ZipFile(archive) as z:
            d=Path(directory)
            self.assertEqual(set(z.namelist()),{"approved.json","metadata.zip","originals.zip",
                                               "swapped.zip","bookmark_backup_receipt.py","README.md","LICENSE"})
            self.assertEqual(z.read(SCRIPT.name),SCRIPT.read_bytes())
            self.assertEqual(z.read("approved.json"),canonical(material()[0]))
            z.extractall(d)
            before={p.name:p.read_bytes() for p in d.iterdir()}
            pin=hashlib.sha256(before["approved.json"]).hexdigest()
            cmd=[sys.executable,"-I","-S",str(d/SCRIPT.name),str(d/"approved.json"),
                 str(d/"metadata.zip"),"--plan-sha256",pin]
            for member,expected in ((None,1),("originals.zip",0),("swapped.zip",1)):
                args=cmd+([] if member is None else ["--evidence-zip",str(d/member)])
                r=subprocess.run(args,cwd=d,capture_output=True)
                self.assertEqual(r.returncode,expected,r.stderr)
            self.assertEqual({p.name:p.read_bytes() for p in d.iterdir()},before)
