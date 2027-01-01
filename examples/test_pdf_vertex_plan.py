import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
from examples.pdf_vertex_plan_review import expected,review_plan

HERE=Path(__file__).resolve().parent
PLAN={"pages":[[{"subtype":"/Polygon","rect":["10.5","20.25","70.125","50.75"],
               "vertices":["10.5","20.25","30.5","50.75","70.125","30.5"],"flags":0,"intent":"/PolygonCloud"}]]}
class PlanTests(unittest.TestCase):
    def test_plan_only_and_captures(self):
        self.assertEqual(len(expected(PLAN)[0]),1)
        for tag in ("6214","730","742"):
            x=json.loads((HERE/f"pdf-vertex-plan-{tag}.json").read_bytes())["cases"]
            self.assertEqual(len(x),24)
            self.assertEqual(sum(not r["receipt"]["matched"] for r in x),10)
            self.assertTrue(all(r["receipt"]["matched"] for r in x if r["mode"]=="explicit"))
    @unittest.skipUnless(importlib.util.find_spec("pypdf"),"optional pypdf")
    def test_native_approved_plan_not_reference_pdf(self):
        from examples.pdf_vertex_occurrence_replay import pdf
        points=[(10.5,20.25),(30.5,50.75),(70.125,30.5)]
        raw=json.dumps(PLAN).encode();pin=hashlib.sha256(raw).hexdigest()
        self.assertTrue(review_plan(raw,pdf("/Polygon",points,exact=True),pin)["matched"])
        wrong=review_plan(raw,pdf("/Polygon",points,exact=False),pin)
        self.assertEqual(wrong["differences"],[{"page":1,"annotation":1,"fields":["vertices"]}])
        self.assertEqual(review_plan(raw,pdf("/Polygon",points[::-1],exact=True),pin)["differences"][0]["fields"],["vertices"])
        with self.assertRaises(ValueError):review_plan(raw,pdf("/Polygon",points,exact=True),"0"*64)
