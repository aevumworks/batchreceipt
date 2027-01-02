import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from examples.movie_extra_roster import review

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/"examples/movie-extra-roster"
class MovieExtras(unittest.TestCase):
    def setUp(self):
        self.a=json.loads((EX/"approved.json").read_bytes())
        self.good=json.loads((EX/"all-parts.json").read_bytes())
        self.bad=json.loads((EX/"primary-and-alternate.json").read_bytes())
    def test_coverage(self):
        self.assertTrue(review(self.a,self.good)["matched"])
        r=review(self.a,self.bad);self.assertFalse(r["matched"])
        self.assertEqual([x["missing"] for x in r["differences"]],[["a-extra2"],["b-extra"]])
        self.assertTrue(review(self.a,list(reversed(self.good)))["matched"])
        self.assertEqual(review(self.a,self.good[:-1])["missing_movies"],["empty"])
    def test_invalid_and_association(self):
        wrong=[{"movie":"a","visible_extras":["a-extra1","a-extra2","b-extra"]},{"movie":"b","visible_extras":["a-extra3"]},self.good[2]]
        self.assertFalse(review(self.a,wrong)["matched"])
        with self.assertRaises(ValueError):review(self.a,self.good+[self.good[0]])
        with self.assertRaises(ValueError):review(self.a+[{"movie":"c","expected_extras":["a-extra1"]}],self.good)
    def test_cli(self):
        p=EX/"approved.json";pin=hashlib.sha256(p.read_bytes()).hexdigest()
        for name,expected in [("all-parts.json",0),("primary-and-alternate.json",1)]:
            q=EX/name;before=(p.read_bytes(),q.read_bytes())
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.movie_extra_roster",str(p),str(q),"--require-approved-sha256",pin],cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(r.returncode,expected)
            self.assertEqual(json.loads(r.stdout),review(self.a,json.loads(before[1])))
            self.assertEqual(before,(p.read_bytes(),q.read_bytes()))
