import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from scripts.build_zipapp import build
from examples.test_tiff_container_receipt import fixture

ROOT=Path(__file__).resolve().parent
class TiffCliTests(unittest.TestCase):
    def test_source_zipapp_parity(self):
        with tempfile.TemporaryDirectory() as d:
            work=Path(d)
            archive=work/"batchreceipt.pyz";archive.write_bytes(build(ROOT))
            tif=work/"fixture.tif";raw=fixture("<",True,32946);tif.write_bytes(raw)
            observed=[]
            for entry in (ROOT/"batchreceipt.py",archive):
                row=[]
                for kind,code,status in (("bigtiff",32946,0),("classic",32946,1),("bigtiff",8,1)):
                    result=subprocess.run([sys.executable,"-I","-S",str(entry),"--verify-tiff-container",str(tif),
                        "--container",kind,"--compression",str(code)],cwd=work,capture_output=True,text=True)
                    self.assertEqual(result.returncode,status,result.stderr)
                    row.append(json.loads(result.stdout))
                self.assertEqual(tif.read_bytes(),raw)
                observed.append(row)
            self.assertEqual(observed[0],observed[1])
