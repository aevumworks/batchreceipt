import hashlib
from io import StringIO
import importlib.util
import unittest
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.csv_multiheader_receipt import review
from examples.csv_multiheader_pad import pad

HEAD = "record,Metrics,Metrics\n,planned,actual\n"
ROWS = ["lot-A,17,31\n", "lot-B,22,37\n", "lot-C,29,41\n"]
CASES = {
    "short-first": HEAD+"lot-A,17\n"+"".join(ROWS[1:]),
    "short-middle": HEAD+ROWS[0]+"lot-B,22\n"+ROWS[2],
    "short-last": HEAD+"".join(ROWS[:2])+"lot-C,29\n",
    "full": HEAD+"".join(ROWS),
    "blank-first": HEAD+"lot-A,17,\n"+"".join(ROWS[1:]),
    "quoted": HEAD+'lot-A,"长,说明"\nlot-B,"第二\n行",met\nlot-C,more,done\n',
}


def receipt(source, candidate):
    return review(source,candidate,hashlib.sha256(source).hexdigest())


class MultiHeaderTests(unittest.TestCase):
    def test_literal_source_and_negative_controls(self):
        raw=CASES["short-first"].encode()
        correct=raw.replace(b"lot-A,17\n",b"lot-A,17,\n")
        self.assertTrue(receipt(raw,correct)["matched"])
        for bad in (correct.replace(b",37",b","),correct.replace(b"actual",b"other"),
                    correct.replace(b"lot-B",b"lot-D"),correct.replace(b",41",b",42")):
            self.assertFalse(receipt(raw,bad)["matched"])
        with self.assertRaises(ValueError):receipt(raw,raw)
        with self.assertRaises(ValueError):review(raw,correct,"0"*64)
        with self.assertRaises(ValueError):receipt(raw,correct+correct.splitlines(keepends=True)[-1])

        # Candidate records can be streamed without retaining their cells,
        # but duplicate IDs, order and all shared cells still matter.
        raw=(HEAD+"".join(f"r{i},{i:05d},x{i}\n" for i in range(4000))).encode()
        records=raw.splitlines(keepends=True)[2:]
        altered=b"".join(raw.splitlines(keepends=True)[:2]+
                         [records[1],records[0]]+records[2:-1]+[b"extra,1,2\n"])
        out=receipt(raw,altered)
        self.assertFalse(out["row_roster_matches"])
        self.assertEqual((out["missing_rows"],out["extra_rows"],out["changed_cells"]),(1,1,0))
        self.assertEqual(receipt(raw,altered.replace(b",00001,x1\n",b",00001,changed\n"))["changed_cells"],1)
        wrong_header=altered.replace(b",actual\n",b",other\n")
        self.assertIsNone(receipt(raw,wrong_header)["changed_cells"])
        for bad in (altered+records[0], altered+b"bad,1\n", HEAD.encode()):
            with self.assertRaises(ValueError):receipt(raw,bad)

    def test_cli_exact_text_and_exit_codes(self):
        raw=(HEAD+'001,00017,"甲,乙"\n002,00023\n').encode()
        good=raw.replace(b"002,00023\n",b"002,00023,\n")
        with TemporaryDirectory() as td:
            source, candidate = Path(td)/"source.csv", Path(td)/"delivery.csv"
            source.write_bytes(raw)
            pin=hashlib.sha256(raw).hexdigest()
            command=[sys.executable,"-S","-B","-m","examples.csv_multiheader_receipt",str(source),str(candidate),"--source-sha256",pin]
            for body, code in ((good,0),(good.replace(b"00017",b"17"),1),(raw,2)):
                candidate.write_bytes(body)
                done=subprocess.run(command,capture_output=True,text=True,check=False)
                self.assertEqual(done.returncode,code,done.stderr)
                self.assertEqual(source.read_bytes(),raw)
                self.assertEqual(candidate.read_bytes(),body)
    def test_pad_exclusive_literal_and_pin(self):
        raw=(HEAD+'001,"甲\r乙"\n002,"丙\n丁",007\n').encode()
        pin=hashlib.sha256(raw).hexdigest()
        body,report=pad(raw,pin)
        self.assertTrue(report["matched"])
        self.assertIn(b'"'+ "甲\r乙".encode()+b'"',body)
        self.assertIn(b'"'+ "丙\n丁".encode()+b'"',body)
        self.assertIn(b",007",body)
        self.assertEqual(pad(body,hashlib.sha256(body).hexdigest())[0],body)
        with self.assertRaises(ValueError):
            pad(raw,"0"*64)
        with TemporaryDirectory() as td:
            src,out=Path(td)/"source.csv",Path(td)/"padded.csv"
            src.write_bytes(raw)
            command=[sys.executable,"-S","-B","-m","examples.csv_multiheader_pad",str(src),str(out),"--source-sha256",pin]
            initial=subprocess.run(command,capture_output=True,check=False)
            self.assertEqual(initial.returncode,0,initial.stderr)
            self.assertEqual(out.read_bytes(),body)
            self.assertEqual(subprocess.run(command,capture_output=True,check=False).returncode,2)
            self.assertEqual(out.read_bytes(),body)
            self.assertEqual(src.read_bytes(),raw)
            self.assertEqual(subprocess.run(command[:6]+[str(src),"--source-sha256",pin],capture_output=True,check=False).returncode,2)
            self.assertEqual(src.read_bytes(),raw)

    @unittest.skipUnless(importlib.util.find_spec("pandas"),"requires pandas")
    def test_native_padded_source_preserves_original_values(self):
        import pandas as pd
        for name,data in CASES.items():
            source=data.encode()
            padded,_=pad(source,hashlib.sha256(source).hexdigest())
            for engine in ("c","python"):
                df=pd.read_csv(StringIO(padded.decode()),header=[0,1],index_col=0,engine=engine,dtype=str,keep_default_na=False)
                delivered=df.to_csv(lineterminator="\n").encode()
                self.assertTrue(receipt(source,delivered)["matched"],(name,engine))

    @unittest.skipUnless(importlib.util.find_spec("pandas"),"requires pandas")
    def test_native_same_headers_and_rows_but_lost_values(self):
        import pandas as pd
        for name,data in CASES.items():
            raw=data.encode()
            for engine in ("c","python"):
                df=pd.read_csv(StringIO(data),header=[0,1],index_col=0,engine=engine,
                               dtype=str,keep_default_na=False)
                out=df.to_csv(lineterminator="\n").encode()
                r=receipt(raw,out)
                self.assertTrue(r["header_matches"],(name,engine))
                self.assertTrue(r["row_roster_matches"],(name,engine))
                bad=engine=="c" and name in ("short-first","quoted")
                self.assertEqual(r["matched"],not bad,(name,engine,r))
                self.assertEqual(r["changed_cells"],2 if bad else 0,(name,engine,r))


if __name__=="__main__":
    unittest.main()
