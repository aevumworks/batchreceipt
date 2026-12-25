"""Check producer CSV before a reader silently disambiguates duplicate headers."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec('pandas'), 'requires pandas')
class CSVHeaderNormalizationReplay(unittest.TestCase):
    def test_raw_header_identity_lost_after_pandas_roundtrip(self):
        import pandas as pd

        with TemporaryDirectory() as td:
            root = Path(td)
            raw = {
                'distinct': b'id,id.1\n001,002\n003,004\n',
                'duplicate': b'id,id\n001,002\n003,004\n',
            }
            frames = {}
            for name, content in raw.items():
                source = root / (name + '-raw.csv')
                source.write_bytes(content)
                frames[name] = pd.read_csv(source, dtype=str)
                self.assertEqual(frames[name].columns.tolist(), ['id', 'id.1'])
                frames[name].to_csv(root / (name + '-normalized.csv'),
                                    index=False, lineterminator='\n')
            self.assertTrue(frames['distinct'].equals(frames['duplicate']))
            self.assertEqual((root/'distinct-normalized.csv').read_bytes(),
                             (root/'duplicate-normalized.csv').read_bytes())
            inputs = [name + '-' + version for name in raw
                      for version in ('raw', 'normalized')]
            contract = root / 'contract.json'
            contract.write_text(json.dumps({'version': 1, 'inputs': [
                {'id': item, 'artifacts': [{'path': item+'.csv', 'kind': 'csv',
                                          'columns': ['id', 'id.1'], 'expected_rows': 2}]}
                for item in inputs]}), encoding='utf-8')
            # The producer only delivers the four trusted, prebuilt fixtures.
            producer = root / 'produce.py'
            producer.write_text('import shutil, sys\nfrom pathlib import Path\n'
                                'for name in sys.argv[3:]:\n'
                                '    shutil.copyfile(Path(sys.argv[1])/name, Path(sys.argv[2])/name)\n',
                                encoding='utf-8')
            receipt = subprocess.run([sys.executable, str(ROOT/'batchreceipt.py'),
                                      '--contract', str(contract), '--stage', str(root/'stage'),
                                      '--', sys.executable, str(producer), str(root), '{out}',
                                      *[item+'.csv' for item in inputs]],
                                     capture_output=True, text=True, check=False)
            self.assertEqual(receipt.returncode, 1, receipt.stderr)
            report = json.loads(receipt.stdout)
            self.assertEqual(report['producer_exit'], 0)
            self.assertEqual(report['retry_candidates'], ['duplicate-raw'])
            self.assertEqual([r['artifacts'][0]['status'] for r in report['inputs']],
                             ['ok', 'ok', 'invalid_csv', 'ok'])
            for name, content in raw.items():
                self.assertEqual((root/(name+'-raw.csv')).read_bytes(), content)
