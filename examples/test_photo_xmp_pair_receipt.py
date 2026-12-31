import copy,hashlib,json,os,shutil,tempfile,unittest
from pathlib import Path
from examples.photo_xmp_pair_receipt import load_plan,review

DEMO=Path(__file__).with_name("photo-xmp-demo")
PLAN=json.loads((DEMO/"approved.json").read_text())

class PairTests(unittest.TestCase):
    def test_native_photo_fixture_needs_no_pillow(self):
        r=review(DEMO,PLAN)
        self.assertTrue(r["matched"]);self.assertEqual(len(r["rows"]),2)
    def test_duplicate_sidecar_path_and_portable_alias(self):
        for alias in (PLAN[0]["sidecar"],PLAN[0]["sidecar"].lower()):
            p=copy.deepcopy(PLAN);p[1]["sidecar"]=alias
            with self.assertRaises(ValueError):load_plan(p)
    def test_swapped_and_missing_keep_full_roster(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"root";shutil.copytree(DEMO,root)
            a=root/PLAN[0]["sidecar"];b=root/PLAN[1]["sidecar"]
            x,y=a.read_bytes(),b.read_bytes();a.write_bytes(y);b.write_bytes(x)
            r=review(root,PLAN)
            self.assertEqual([x["photo_matches"] for x in r["rows"]],[True,True])
            self.assertEqual([x["sidecar_matches"] for x in r["rows"]],[False,False])
            a.unlink();r=review(root,PLAN)
            self.assertEqual(len(r["rows"]),2);self.assertEqual(r["rows"][0]["sidecar_status"],"missing")
    def test_explicit_absent_is_not_empty(self):
        p=copy.deepcopy(PLAN);p[0]["tags"]=None
        self.assertFalse(review(DEMO,p)["matched"])
    def test_malformed_plan_rejects_before_lookups(self):
        p=copy.deepcopy(PLAN);p[1]["id"]=p[0]["id"]
        with self.assertRaises(ValueError):review(Path("nonexistent"),p)
