"""Verify explicit index acceptance in source and single-file zipapp."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from scripts.build_zipapp import build

ROOT=Path(__file__).resolve().parent

class IndexCliTests(unittest.TestCase):
    def test_source_and_zipapp_index_receipts(self):
        raw=b"a,b\n-,1,-\ny,-,4\n"
        plan=b'{"index_name":"id","columns":["a","b"],"null_values":{"a":["-"]}}'
        good=b'{"columns":["a","b"],"index":["-","y"],"values":[["1","-"],[null,"4"]]}'
        bad=b'{"columns":["a","b"],"index":[null,"y"],"values":[["1",null],[null,"4"]]}'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/"batchreceipt.pyz";archive.write_bytes(build(ROOT))
            all_results=[]
            for entry in (ROOT/"batchreceipt.py",archive):
                work=root/entry.suffix[1:];work.mkdir()
                a,b,c,d=[work/n for n in ("source.csv","plan.json","obs.json","explicit.csv")]
                a.write_bytes(raw);b.write_bytes(plan);c.write_bytes(good)
                pins=["--require-source-sha256",hashlib.sha256(raw).hexdigest(),"--require-plan-sha256",hashlib.sha256(plan).hexdigest()]
                def run(mode,dest,checks=pins):
                    return subprocess.run([sys.executable,"-I","-S",str(entry),mode,str(a),str(b),str(dest),*checks],cwd=work,capture_output=True)
                normalized=run("--normalize-index-csv",d)
                self.assertEqual(normalized.returncode,0,normalized.stderr)
                fixed=d.read_bytes()
                self.assertEqual(fixed,b"id,a,b\r\n-,1,-\r\ny,-,4\r\n")
                self.assertEqual(run("--normalize-index-csv",d).returncode,2)
                self.assertEqual(d.read_bytes(),fixed)
                received=run("--verify-index-csv",c)
                self.assertEqual(received.returncode,0,received.stderr)
                c.write_bytes(bad)
                changed=run("--verify-index-csv",c)
                self.assertEqual(changed.returncode,1,changed.stderr)
                self.assertEqual(run("--verify-index-csv",c,pins[:-1]+["0"*64]).returncode,2)
                self.assertEqual((a.read_bytes(),b.read_bytes(),c.read_bytes()),(raw,plan,bad))
                all_results.append((fixed,normalized.stdout,received.stdout,changed.stdout))
            self.assertEqual(*all_results)
