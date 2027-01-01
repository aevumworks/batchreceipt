import copy
import json
from pathlib import Path
import unittest
from examples.restic_daily_review import review

D=Path(__file__).parent/'examples/restic-daily'
def load(name):return json.loads((D/name).read_text(encoding='utf8'))

class ResticDailyTests(unittest.TestCase):
    def test_native_plan(self):
        s=load('snapshots.json')
        for n,expected in [(1,True),(2,True),(3,False),(4,True),(-1,True)]:
            with self.subTest(n=n):
                r=review(s,load(f'dry-run-{n}.json'),n)
                self.assertEqual(r['coverage_matches'],expected)
                self.assertEqual(r['missing_required_days'],[] if expected else ['2026-12-27'])
    def test_independent_control(self):
        s=load('snapshots.json')
        keep=[x for x in s if 'T00:15:00' not in x['time']]
        remove=[x for x in s if x not in keep]
        self.assertTrue(review(s,[{'keep':keep,'remove':remove}],3)['coverage_matches'])
    def test_falsified_partition(self):
        s=load('snapshots.json')
        p=load('dry-run-3.json')
        for mutate in [lambda g:g['remove'].clear(),lambda g:g['keep'].append(g['remove'][0]),
                       lambda g:g['keep'][0].update(time='2020-01-01T00:00:00Z')]:
            bad=copy.deepcopy(p); mutate(bad[0])
            with self.assertRaises(ValueError):review(s,bad,3)
    def test_scope(self):
        s=load('snapshots.json');p=load('dry-run-3.json')
        with self.assertRaises(ValueError):review(s,p+p,3)
        with self.assertRaises(ValueError):review(s,p,0)

    def test_actual_cli_read_only(self):
        import subprocess,sys
        src,plan=D/'snapshots.json',D/'dry-run-3.json'
        hashes=(src.read_bytes(),plan.read_bytes())
        cmd=[sys.executable,'-S','-B',str(D.parent/'restic_daily_review.py'),str(src),str(plan),'--keep-daily','3']
        r=subprocess.run(cmd,capture_output=True)
        self.assertEqual(r.returncode,1)
        self.assertEqual(json.loads(r.stdout)['missing_required_days'],['2026-12-27'])
        self.assertEqual((src.read_bytes(),plan.read_bytes()),hashes)
