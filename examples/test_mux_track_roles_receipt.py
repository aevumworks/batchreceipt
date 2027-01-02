import copy,json,unittest
from pathlib import Path
from examples.mux_track_roles_receipt import review
PLAN=json.loads((Path(__file__).parent/"mux-track-roles-observed.json").read_text())["plan"]
class RolesTests(unittest.TestCase):
    def test_reverse(self):
        self.assertTrue(review(PLAN,list(reversed(PLAN)))["accepted"])
    def test_wrong_binding(self):
        x=copy.deepcopy(PLAN);x[1]["language"],x[2]["language"]=x[2]["language"],x[1]["language"]
        r=review(PLAN,x);self.assertTrue(r["payload_matches"]);self.assertFalse(r["accepted"]);self.assertEqual(r["changed_role_bindings"],2)
    def test_missing(self):
        r=review(PLAN,PLAN[:-1]);self.assertFalse(r["accepted"]);self.assertEqual(r["missing_tracks"],1)
    def test_duplicate(self):
        with self.assertRaises(ValueError):review(PLAN,PLAN+[PLAN[-1]])
    def test_wrong_disposition(self):
        x=copy.deepcopy(PLAN);x[-1]["default"]=1-x[-1]["default"];self.assertFalse(review(PLAN,x)["accepted"])
if __name__=="__main__":unittest.main()
