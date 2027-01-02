import hashlib
from importlib.util import find_spec
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.docx_selected_batch_review import observe,SCHEMA
from examples.test_docx_selected_delivery import make_selected_docx


@unittest.skipUnless(find_spec("docx"),"native python-docx optional")
class SelectedBatchTests(unittest.TestCase):
    def test_actual_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);approved=root/"approved";stage=root/"stage";approved.mkdir();stage.mkdir()
            a=approved/"A.docx";make_selected_docx(a,"approved")
            for case in ("approved","link","bookmark","control","revision","duplicate"):
                make_selected_docx(stage/(case+".docx"),case)
            (stage/"empty.docx").touch()
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            def job(case):return {"id":case,"approved":"A.docx","approved_sha256":pin,"file":case+".docx"}
            plan=root/"plan.json"
            def check(names,code):
                plan.write_text(json.dumps({"schema":SCHEMA,"jobs":[job(c) for c in names]}))
                ph=hashlib.sha256(plan.read_bytes()).hexdigest()
                args=[sys.executable,"-S","-B","-m","examples.docx_selected_batch_review","--approved",str(approved),
                      "--stage",str(stage),"--plan",str(plan),"--require-plan-sha256",ph]
                q=subprocess.run(args,capture_output=True,text=True)
                self.assertEqual(q.returncode,code,q.stderr+q.stdout)
                return json.loads(q.stdout)
            before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in stage.iterdir()}
            self.assertTrue(check(["approved"],0)["matches"])
            r=check(["approved","link","bookmark","control","revision","missing","empty"],1)
            self.assertEqual([x["status"] for x in r["jobs"]],["match"]+["different"]*4+["missing","empty"])
            r=check(["link","duplicate"],2)
            self.assertEqual([x["status"] for x in r["jobs"]],["different","unavailable"])
            self.assertEqual(r["jobs"][1]["receipt"]["gates"]["revision"],"difference")
            self.assertEqual(r["jobs"][1]["receipt"]["gates"]["control"],"unavailable")
            self.assertEqual(before,{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in stage.iterdir()})
            self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(),pin)
            # Invalid approval must fail before any candidate receipt is accepted.
            make_selected_docx(a,"duplicate")
            badpin=hashlib.sha256(a.read_bytes()).hexdigest()
            plan.write_text(json.dumps({"schema":SCHEMA,"jobs":[{**job("approved"),"approved_sha256":badpin}]}))
            with self.assertRaises(ValueError):observe(approved,stage,plan,hashlib.sha256(plan.read_bytes()).hexdigest())


class CoreAdmissionTests(unittest.TestCase):
    def test_invalid_returned_source_receipt_stops_review(self):
        from examples import docx_batch_review_core as core
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);approved=root/"approved";stage=root/"stage";approved.mkdir();stage.mkdir()
            source=b"fictional source";a=approved/"A.docx";a.write_bytes(source)
            (stage/"out.docx").write_bytes(b"candidate")
            plan=root/"plan.json";plan.write_text(json.dumps({"schema":SCHEMA,"jobs":[
                {"id":"A","approved":"A.docx","approved_sha256":hashlib.sha256(source).hexdigest(),"file":"out.docx"}]}))
            calls=[]
            def unavailable(a,b,pin):
                calls.append((a,b));return {"matched":False,"unavailable":True}
            with self.assertRaises(ValueError):
                core.observe(approved,stage,plan,hashlib.sha256(plan.read_bytes()).hexdigest(),
                             schema=SCHEMA,scope="fixture",compare=unavailable)
            self.assertEqual(calls,[(source,source)])


if __name__=="__main__":unittest.main()
