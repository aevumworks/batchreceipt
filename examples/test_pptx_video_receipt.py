import unittest
import json
import subprocess
import sys
from examples.pptx_video_receipt import review,sha
from examples.pptx_video_replay import FIX,approved,replay

class VideoReceiptTest(unittest.TestCase):
    def test_actual_pptx(self):
        self.assertEqual(replay((FIX/'correct.pptx').read_bytes()),
            {'correct':0,'media_swap':1,'poster_swap':1,'volume':1,'missing_timing':2})

    def test_plan_independent_source_digests(self):
        plan=(FIX/'approved.json').read_bytes()
        self.assertEqual(json.loads(plan),approved())
        raw=(FIX/'correct.pptx').read_bytes()
        with self.assertRaises(ValueError):review(raw,plan,'0'*64)
        desired=approved();desired[0]['videos'][0]['volume']=0
        b=json.dumps(desired).encode()
        self.assertEqual(review(raw,b,sha(b))['changed_slide_ordinals'],[0])

    def test_cli(self):
        plan=FIX/'approved.json';deck=FIX/'correct.pptx'
        raw=deck.read_bytes()
        r=subprocess.run([sys.executable,'-S','-B','-m','examples.pptx_video_receipt',
            str(plan),str(deck),'--require-plan-sha256',sha(plan.read_bytes())],capture_output=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)['videos'],4)
        self.assertEqual(deck.read_bytes(),raw)
