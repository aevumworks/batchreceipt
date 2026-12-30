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


    def test_streamed_comparison_exact_order_nulls_and_late_validation(self):
        import csv,io,random
        from batchreceipt import review_index_csv
        plan={"index_name":"id","columns":["a","b","c"],"null_values":{"a":["-"],"c":[""]}}
        rng=random.Random(1024)
        for count in (0,1,2,31,100):
            original=[[str(i),rng.choice(["-","a","甲"]),rng.choice(["-","", "a,\nb"]),
                       rng.choice(["", "text", "🦤"])] for i in range(count)]
            stream=io.StringIO(newline="")
            w=csv.writer(stream)
            w.writerow(plan["columns"]);w.writerows(original)
            raw=stream.getvalue().encode("utf-8-sig")
            pin=hashlib.sha256(raw).hexdigest()
            base_ids=[r[0] for r in original]
            base_values=[[None if a=="-" else a,b,None if c=="" else c]
                         for _,a,b,c in original]
            variants=[(base_ids,base_values),(base_ids[::-1],base_values[::-1]),
                      (base_ids[:-1],base_values+[[None,"extra",""]]),
                      (base_ids+[None],base_values[:-1]),
                      (base_ids,[["wrong"]]*count),([],[])]
            for ids,values in variants:
                for cols in (plan["columns"],plan["columns"][::-1]):
                    r=review_index_csv(raw,plan,pin,{"columns":cols,"index":ids,"values":values})
                    id_diffs=sum(a!=b for a,b in zip(ids,base_ids))+abs(len(ids)-count)
                    value_diffs=sum(a!=b for a,b in zip(values,base_values))+abs(len(values)-count)
                    self.assertEqual(r,{"matched":cols==plan["columns"] and not id_diffs and not value_diffs,
                                        "columns_matched":cols==plan["columns"],
                                        "index_matched":not id_diffs,"values_matched":not value_diffs,
                                        "index_differences":id_diffs,"different_value_rows":value_diffs,
                                        "expected_rows":count,"observed_rows":len(values),"approved_sha256":pin})
            if count:
                invalid=raw+b"0,x,y,z\r\n"
                with self.assertRaises(ValueError):
                    review_index_csv(invalid,plan,hashlib.sha256(invalid).hexdigest(),
                                     {"columns":[],"index":[],"values":[]})

    def test_streamed_normalization_preserves_literal_rows(self):
        import csv,io,random
        from batchreceipt import normalize_index_csv_header

        plan={"index_name":"编号 id","columns":["a","b","c"],"null_values":{"a":["-"]}}
        rng=random.Random(42)
        for n in (0,1,2,17,1000,20_000):
            rows=[[str(i),rng.choice(["-","甲","a\rb","x\ny"]),rng.choice(["","a,b",'"quote"']),
                   rng.choice(["🦤","\r\n","0"])] for i in range(n)]
            for encoding,line in (("utf-8-sig","\r\n"),("utf-8","\n")):
                # Quote all fields, including embedded carriage returns.
                s=io.StringIO(newline="")
                w=csv.writer(s,lineterminator=line,quoting=csv.QUOTE_ALL)
                w.writerow(plan["columns"]);w.writerows(rows)
                raw=s.getvalue().encode(encoding)
                pinned=hashlib.sha256(raw).hexdigest()
                expected=io.StringIO(newline="")
                w=csv.writer(expected,lineterminator="\r\n")
                w.writerow([plan["index_name"],*plan["columns"]]);w.writerows(rows)
                self.assertEqual(normalize_index_csv_header(raw,plan,pinned),
                                 expected.getvalue().encode("utf-8"))
                if n:
                    for tail in (b"0,a,b,c\r\n",b"new,a,b\r\n",b'new,"unfinished',b"new,a,b,\x00\r\n"):
                        invalid=raw+tail
                        with self.assertRaises((ValueError,csv.Error)):
                            normalize_index_csv_header(invalid,plan,hashlib.sha256(invalid).hexdigest())
