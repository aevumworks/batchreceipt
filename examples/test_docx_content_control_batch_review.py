import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from examples.docx_content_control_batch_review import observe, validate, SCHEMA
from examples.try_docx_content_control_batch import fixture, trial


class ControlBatchTests(unittest.TestCase):
    def test_trial(self):
        result=trial()
        self.assertTrue(result["fixtures_unchanged"])
        self.assertEqual([result[k]["exit"] for k in ("exact","differences","unavailable")],[0,1,2])

    def test_invalid_plan_and_source(self):
        with TemporaryDirectory() as root:
            root=Path(root)
            approved,stage=root/"approved",root/"stage"
            approved.mkdir();stage.mkdir()
            src=fixture()
            (approved/"A.docx").write_bytes(src)
            (stage/"out.docx").write_bytes(src)
            plan={"schema":SCHEMA,"jobs":[{"id":"A","approved":"A.docx","file":"out.docx","approved_sha256":hashlib.sha256(src).hexdigest()}]}
            raw=json.dumps(plan).encode()
            p=root/"plan.json"
            p.write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            self.assertEqual(observe(approved,stage,p,pin)[1],0)
            with self.assertRaises(ValueError):
                observe(approved,stage,p,"0"*64)
            (approved/"A.docx").write_bytes(fixture("Different"))
            with self.assertRaises(ValueError):
                observe(approved,stage,p,pin)
            with self.assertRaises(ValueError):
                validate({**plan,"schema":"batchreceipt.docx-bookmark-batch.v1"})
            with self.assertRaises(ValueError):
                validate({**plan,"jobs":[*plan["jobs"],{**plan["jobs"][0],"id":"B","file":"OUT.docx"}]})


if __name__=="__main__":
    unittest.main()
