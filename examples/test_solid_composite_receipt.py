import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.solid_composite_receipt import review

PLAN={"width":3,"height":1,"foreground":[240,210,170],"background":[250,230,190]}


class SolidCompositeTests(unittest.TestCase):
    def test_invalid_mask_halo_and_same_hull_wrong_formula(self):
        good=bytes([250,230,190,245,220,180,240,210,170])
        self.assertTrue(review(PLAN,[0,.5,1],good)["matched"])
        bad=bytes([250,230,190,185,180,130,240,210,170])
        result=review(PLAN,[0,.5,1],bad)
        self.assertEqual(result["outside_convex_rgb_pixels"],1)
        self.assertEqual(result["formula_mismatch_valid_alpha_pixels"],1)
        wrong=bytes([250,230,190,240,210,170,240,210,170])
        result=review(PLAN,[0,.5,1],wrong)
        self.assertFalse(result["matched"])
        self.assertEqual(result["outside_convex_rgb_pixels"],0)
        self.assertEqual(result["formula_mismatch_valid_alpha_pixels"],1)
        self.assertEqual(review(PLAN,[0,-.1,1.2],good)["invalid_alpha_pixels"],2)
        self.assertEqual(review(PLAN,[0,float("nan"),True],good)["invalid_alpha_pixels"],2)
        with self.assertRaises(ValueError):review(PLAN,[0,.5],good)
        with self.assertRaises(ValueError):review(PLAN,[0,.5,1],good[:-1])

    def test_cli_pin_and_changed_frame(self):
        with tempfile.TemporaryDirectory() as d:
            p,m,r=[Path(d)/n for n in ("plan.json","mask.json","frame.rgb")]
            p.write_text(json.dumps(PLAN),encoding="utf8")
            m.write_text("[0,0.5,1]",encoding="utf8")
            pp=hashlib.sha256(p.read_bytes()).hexdigest()
            mp=hashlib.sha256(m.read_bytes()).hexdigest()
            cmd=[sys.executable,"-S","-B","-m","examples.solid_composite_receipt",
                 str(p),str(m),str(r),"--require-plan-sha256",pp,"--require-mask-sha256"]
            r.write_bytes(bytes([250,230,190,245,220,180,240,210,170]))
            self.assertEqual(subprocess.run(cmd+[mp],capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            r.write_bytes(bytes(9))
            self.assertEqual(subprocess.run(cmd+[mp],capture_output=True).returncode,1)
