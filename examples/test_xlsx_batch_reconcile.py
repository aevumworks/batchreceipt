import copy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from examples.xlsx_batch_reconcile import reconcile,sha
from examples.xlsx_batch_review import observe

ROOT=Path(__file__).resolve().parents[1]


def raw(x):return json.dumps(x,sort_keys=True).encode()


class WorkbookReconcileTests(unittest.TestCase):
    def setUp(self):
        self.plan={"schema":"batchreceipt.xlsx-batch-review.v1","template_sha256":"a"*64,"sheet":"Report",
                   "policy_cells":[],"checks":["print-scope"],
                   "jobs":[{"id":"a","file":"a.xlsx","cells":[{"kind":"literal","sheet":"Report","cell":"A2","value":2}]}]}
        self.pin=sha(raw(self.plan))
        self.report={"scope":"selected_workbook_batch_acceptance","plan_sha256":self.pin,
                     "template_sha256":"a"*64,"producer_executed":False,"matches":True,
                     "jobs":[{"id":"a","file":"a.xlsx","inventory":"present","checks":{"cells":"match","print-scope":"match"},
                              "status":"match","sha256":"b"*64}]}
    def check(self,after,before=None):
        old=raw(self.report if before is None else before)
        return reconcile(self.plan,self.pin,old,raw(after),sha(old))
    def test_same_receipt_does_not_mean_fresh_workbook(self):
        r,code=self.check(self.report)
        self.assertEqual((r["counts"],code),({"unchanged_accepted":1},0))
        self.assertFalse(r["retry_authorized"])
        after=copy.deepcopy(self.report);after["jobs"][0]["sha256"]="c"*64
        r,code=self.check(after)
        self.assertEqual((r["counts"],code),({"changed_still_matching":1},1))
        self.assertFalse(r["jobs"][0]["same_snapshot"])
        before=copy.deepcopy(self.report);before["matches"]=False
        before["jobs"][0].update(status="different",checks={"cells":"different","print-scope":"match"})
        r,code=self.check(self.report,before)
        self.assertEqual((r["counts"],code),({"recovered":1},0))
        unavailable=copy.deepcopy(self.report);unavailable["matches"]=None
        unavailable["jobs"][0].update(status="unavailable",checks={"cells":"unavailable","print-scope":"unavailable"})
        r,code=self.check(self.report,unavailable)
        self.assertEqual((r["counts"],code),({"now_matching_prior_unavailable":1},1))
    def test_inconsistent_receipts_not_accepted(self):
        for change in ({"matches":False},{"plan_sha256":"b"*64},{"producer_executed":True}):
            bad=copy.deepcopy(self.report);bad.update(change)
            with self.assertRaises(ValueError):self.check(bad)
        for change in ({"status":"different"},{"file":"other.xlsx"},{"inventory":"missing"},{"sha256":None},
                       {"checks":{"cells":"match","print-scope":"different"}}):
            bad=copy.deepcopy(self.report);bad["jobs"][0].update(change)
            with self.assertRaises(ValueError):self.check(bad)
        with self.assertRaises(ValueError):reconcile(self.plan,self.pin,raw(self.report),raw(self.report),"0"*64)
    def test_native_resubmission_receipts(self):
        try:import xlsxwriter,openpyxl
        except ImportError:self.skipTest("requires native workbook reader and writer")
        with TemporaryDirectory() as td:
            root=Path(td);old=root/"old";new=root/"new";old.mkdir();new.mkdir()
            ref=root/"approved.xlsx"
            def create(path,cache=4,note="original"):
                with xlsxwriter.Workbook(path) as book:
                    book.set_properties({"comments":note})
                    ws=book.add_worksheet("Report");ws.write_number("A2",2);ws.write_formula("B2","=A2*2",None,cache)
                    ws.print_area("A1:B2")
            create(ref);good=ref.read_bytes()
            stale=root/"stale.xlsx";create(stale,0);bad=b"not a workbook"
            changed=root/"changed.xlsx";create(changed,note="changed but not in selected contract")
            ids=("same","changed","fixed","regressed","unresolved","prior_unknown","current_unknown")
            plan={**self.plan,"template_sha256":sha(good),"jobs":[{"id":i,"file":i+".xlsx","cells":[
                {"kind":"literal","sheet":"Report","cell":"A2","value":2},
                {"sheet":"Report","cell":"B2","formula":"=A2*2","value":4}]} for i in ids]}
            p=root/"plan.json";p.write_bytes(raw(plan));pin=sha(p.read_bytes())
            for i in ids:
                (old/(i+".xlsx")).write_bytes(bad if i=="prior_unknown" else stale.read_bytes() if i in ("fixed","unresolved") else good)
                if i!="regressed":
                    (new/(i+".xlsx")).write_bytes(bad if i=="current_unknown" else stale.read_bytes() if i=="unresolved" else changed.read_bytes() if i=="changed" else good)
            def state():return {str(f.relative_to(root)):sha(f.read_bytes()) for d in (old,new) for f in d.iterdir()}
            before=state()
            a,exit_a=observe(ref,old,p,pin);b,exit_b=observe(ref,new,p,pin)
            self.assertEqual((exit_a,exit_b),(2,2))
            expected={"same":"unchanged_accepted","changed":"changed_still_matching","fixed":"recovered",
                      "regressed":"regressed","unresolved":"unresolved","prior_unknown":"now_matching_prior_unavailable",
                      "current_unknown":"unavailable"}
            prior=root/"prior.json";current=root/"current.json";prior.write_bytes(raw(a));current.write_bytes(raw(b))
            for opt in (False,True):
                cmd=[sys.executable,"-S","-B"]+(["-O"] if opt else [])+["-m","examples.xlsx_batch_reconcile",
                     "--plan",str(p),"--require-plan-sha256",pin,"--prior",str(prior),
                     "--require-prior-sha256",sha(prior.read_bytes()),"--current",str(current)]
                result=subprocess.run(cmd,cwd=ROOT,capture_output=True,timeout=20)
                self.assertEqual(result.returncode,2,result.stderr)
                r=json.loads(result.stdout)
                self.assertEqual({j["id"]:j["classification"] for j in r["jobs"]},expected)
                self.assertFalse(r["retry_authorized"])
            self.assertEqual(state(),before)
