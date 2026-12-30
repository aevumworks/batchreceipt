"""Verify source/zipapp parity outside the checkout, with no optional dependencies."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from scripts.build_zipapp import build

ROOT=Path(__file__).resolve().parent


class MultiheaderCliTests(unittest.TestCase):
    def test_source_and_zipapp_parity(self):
        raw=b"Group,A,A\n,qty,cost\nr0,001\nr1,002,003\n"
        pin=hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            archive=root/"batchreceipt.pyz";archive.write_bytes(build(ROOT))
            outcomes=[]
            for entry in (ROOT/"batchreceipt.py",archive):
                work=root/entry.suffix[1:];work.mkdir()
                src=work/"source.csv";src.write_bytes(raw)
                candidate=work/"padded.csv"
                def run(*args):
                    return subprocess.run([sys.executable,"-I","-S",str(entry),*args],
                                          cwd=work,capture_output=True,text=True)
                pad=run("--pad-multiheader-csv",str(src),str(candidate),"--source-sha256",pin)
                self.assertEqual(pad.returncode,0,pad.stderr)
                padded=candidate.read_bytes()
                self.assertTrue(json.loads(pad.stdout)["matched"])
                self.assertEqual(run("--pad-multiheader-csv",str(src),str(candidate),"--source-sha256",pin).returncode,2)
                self.assertEqual(candidate.read_bytes(),padded)
                good=run("--verify-multiheader-csv",str(src),str(candidate),"--source-sha256",pin)
                self.assertEqual(good.returncode,0,good.stderr)
                candidate.write_bytes(padded.replace(b"003",b""))
                bad=run("--verify-multiheader-csv",str(src),str(candidate),"--source-sha256",pin)
                self.assertEqual(bad.returncode,1,bad.stderr)
                wrong_pin=run("--verify-multiheader-csv",str(src),str(candidate),"--source-sha256","0"*64)
                self.assertEqual(wrong_pin.returncode,2)
                self.assertEqual(src.read_bytes(),raw)
                self.assertEqual(candidate.read_bytes(),padded.replace(b"003",b""))
                outcomes.append((padded,json.loads(pad.stdout),json.loads(good.stdout),json.loads(bad.stdout)))
            self.assertEqual(outcomes[0],outcomes[1])

    def test_streamed_padding_exact_literal_bytes_and_late_duplicate(self):
        import csv,io
        from batchreceipt import pad_multiheader_csv
        header=[["record","A","A","B"],["","q","n","m"]]
        for n in (1,2,17,2000):
            rows=[[str(i),"甲,乙\r\n🦤"+str(i),"001",""][:2+i%3] for i in range(n)]
            source=io.StringIO(newline="")
            w=csv.writer(source,lineterminator="\r\n")
            w.writerows(header+rows)
            raw=source.getvalue().encode("utf-8-sig")
            expected=io.StringIO(newline="")
            w=csv.writer(expected,lineterminator="\r\n")
            w.writerows(header+[r+[""]*(4-len(r)) for r in rows])
            body,report=pad_multiheader_csv(raw,hashlib.sha256(raw).hexdigest())
            self.assertEqual(body,expected.getvalue().encode("utf-8"))
            self.assertTrue(report["matched"])
            self.assertEqual(report["source_trailing_absences"],sum(4-len(r) for r in rows))
            malformed=raw+b"0,a,b,c\r\n"
            with self.assertRaises(ValueError):
                pad_multiheader_csv(malformed,hashlib.sha256(malformed).hexdigest())


if __name__=="__main__":unittest.main()
