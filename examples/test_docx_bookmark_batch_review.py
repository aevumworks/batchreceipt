import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from examples.docx_bookmark_batch_review import observe,validate
from examples.try_docx_bookmark_batch import make,trial

def sha(x):return hashlib.sha256(x).hexdigest()
class BatchTests(unittest.TestCase):
    def test_install_free_trial(self):
        p=subprocess.run([sys.executable,"-S","-B","-m","examples.try_docx_bookmark_batch"],capture_output=True,text=True,timeout=30)
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertTrue(json.loads(p.stdout)["demo_ok"])
    def test_pinned_roster_and_invalid_delivery(self):
        with TemporaryDirectory() as d:
            root=Path(d);a=root/"approved";s=root/"stage";a.mkdir();s.mkdir()
            src=make("good");(a/"source.docx").write_bytes(src)
            plan={"schema":"batchreceipt.docx-bookmark-batch.v1","jobs":[dict(id="A",file="out.docx",approved="source.docx",approved_sha256=sha(src))]}
            raw=json.dumps(plan).encode();p=root/"plan.json";p.write_bytes(raw);pin=sha(raw)
            (s/"out.docx").write_bytes(make("good"))
            self.assertEqual(observe(a,s,p,pin)[1],0)
            (s/"out.docx").write_bytes(b"broken")
            self.assertEqual(observe(a,s,p,pin)[1],2)
            (s/"out.docx").write_bytes(b"")
            self.assertEqual(observe(a,s,p,pin)[1],1)
            with self.assertRaises(ValueError):observe(a,s,p,"0"*64)
            (a/"source.docx").write_bytes(make("missing"))
            with self.assertRaises(ValueError):observe(a,s,p,pin)
            plan["jobs"].append(dict(plan["jobs"][0],id="B",file="OUT.docx"))
            with self.assertRaises(ValueError):validate(plan)
    def test_trial(self):self.assertTrue(trial()["fixtures_unchanged"])
if __name__=="__main__":unittest.main()
