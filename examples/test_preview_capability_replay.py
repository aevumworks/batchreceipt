from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from preview_capability_replay import probe

ROOT=Path(__file__).resolve().parents[1]


class PreviewCapabilityTest(unittest.TestCase):
    def test_current_portable_cli_capabilities(self):
        with tempfile.TemporaryDirectory() as folder:
            app=Path(folder)/'app.pyz'
            subprocess.run([sys.executable,str(ROOT/'scripts'/'build_zipapp.py'),'--out',str(app)],
                           cwd=ROOT,capture_output=True,check=True,timeout=30)
            result=probe(app)
            self.assertEqual({k:result[k] for k in ('version','demo','compile_three','compile_four','validate_contract')},
                             dict.fromkeys(('version','demo','compile_three','compile_four','validate_contract'),0))
            for name,status,created in [('ordinary_extra',0,True),('digest_mismatch',1,True),
                                        ('exact_inventory',1,True),('correct_contract_pin',0,True),
                                        ('wrong_contract_pin',2,False)]:
                self.assertEqual(result[name],{'exit':status,'stage_created':created})
            self.assertEqual(result['verify_existing_with_extra'],1)
