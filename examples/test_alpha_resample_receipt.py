import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.alpha_resample_receipt import review

PLAN={"source_size":[2,1],"output_size":[2,1],"background":[100,100,100]}
SA=bytes([0,0,0,0,200,50,40,255])
SB=bytes([255,0,255,0,200,50,40,255])
OUT=bytes([100,100,100,150,75,70])

class AlphaResampleTests(unittest.TestCase):
    def test_equivalent_source_nonvacuous_output(self):
        self.assertTrue(review(PLAN,SA,SB,OUT,OUT)["matched"])
        changed=bytes([100,100,100,151,75,70])
        result=review(PLAN,SA,SB,OUT,changed)
        self.assertEqual(result["different_output_pixels"],1)
        self.assertFalse(result["matched"])
        blank=bytes([100,100,100]*2)
        self.assertFalse(review(PLAN,SA,SB,blank,blank)["matched"])
        for alt in (SA,bytes([255,0,255,1,200,50,40,255]),bytes([255,0,255,0,199,50,40,255])):
            with self.assertRaises(ValueError):review(PLAN,SA,alt,OUT,OUT)

    def test_cli_pins(self):
        with tempfile.TemporaryDirectory() as d:
            paths=[Path(d)/str(i) for i in range(5)]
            data=[json.dumps(PLAN).encode(),SA,SB,OUT,OUT]
            for p,v in zip(paths,data):p.write_bytes(v)
            pins=[hashlib.sha256(v).hexdigest() for v in data[:3]]
            cmd=[sys.executable,"-S","-B","-m","examples.alpha_resample_receipt",*map(str,paths),
                 "--require-plan-sha256",pins[0],"--require-source-a-sha256",pins[1],"--require-source-b-sha256"]
            self.assertEqual(subprocess.run(cmd+[pins[2]],capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            paths[-1].write_bytes(bytes(6))
            self.assertEqual(subprocess.run(cmd+[pins[2]],capture_output=True).returncode,1)
