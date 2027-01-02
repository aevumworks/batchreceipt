import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest
from examples.place_roster_receipt import review

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/"examples/place-roster"
class Places(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads((EX/"approved.json").read_bytes())
        self.correct=json.loads((EX/"explicit-tuple.json").read_bytes())
        self.city=json.loads((EX/"city-only.json").read_bytes())
    def test_real_projection(self):
        a=review(self.rows,self.city);b=review(self.rows,self.correct)
        self.assertFalse(a["matched"]);self.assertTrue(b["matched"])
        self.assertEqual(b["complete_groups"],6);self.assertEqual(b["unresolved_source_ids"],["a7","a8"])
    def test_multiple_and_unknown(self):
        self.assertTrue(review(self.rows,["a2" if i=="a1" else i for i in self.correct])["matched"])
        r=review(self.rows,self.correct+["a2","a7","unknown"])
        self.assertFalse(r["matched"]);self.assertTrue(r["multiple_representatives"]);self.assertEqual(r["unexpected_asset_ids"],["a7","unknown"])
        with self.assertRaises(ValueError):review(self.rows,self.correct+[self.correct[0]])
        with self.assertRaises(ValueError):review(self.rows+[self.rows[0]],self.correct)
        with self.assertRaises(ValueError):review([self.rows[6]],[])
    def test_cli(self):
        p=EX/"approved.json";pin=hashlib.sha256(p.read_bytes()).hexdigest()
        for name,expected in [("explicit-tuple.json",0),("city-only.json",1)]:
            other=EX/name;before=(p.read_bytes(),other.read_bytes())
            args=[sys.executable,"-S","-B","-m","examples.place_roster_receipt",str(p),str(other),"--require-approved-sha256",pin]
            proc=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(proc.returncode,expected)
            self.assertEqual(json.loads(proc.stdout),review(self.rows,json.loads(before[1])))
            self.assertEqual(before,(p.read_bytes(),other.read_bytes()))
