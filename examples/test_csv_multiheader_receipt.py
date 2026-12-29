import hashlib
from io import StringIO
import importlib.util
import unittest
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.csv_multiheader_receipt import review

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
