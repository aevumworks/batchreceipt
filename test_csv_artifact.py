import json
import csv
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys
import subprocess

from batchreceipt import ContractError, inspect_artifact, load_contract, cli_csv_field_limit


class CSVArtifactTests(unittest.TestCase):
    def setUp(self):
        root=TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.root=Path(root.name)
        self.art={"path":"out.csv","kind":"csv","columns":["id","note"],"expected_rows":2}

    def check(self, content, expected, art=None):
        (self.root/"out.csv").write_bytes(content)
        self.assertEqual(inspect_artifact(self.root, self.art if art is None else art, "input")[0], expected)

    def test_real_record_count_multiline_and_bom(self):
        self.check(b'\xef\xbb\xbfid,note\r\na,"a\r\nb"\r\nb,c\r\n', "ok")
        self.check(b'id,note\na,b\n', "wrong_row_count")
        self.check(b'id,note\n', "wrong_row_count")
        self.check(b'id,note\n', "ok", {**self.art,"expected_rows":0})

    def test_wrong_schema_and_malformed(self):
        self.check(b'note,id\na,b\nc,d\n', "wrong_header")
        self.check(b'id,id\na,b\nc,d\n', "invalid_csv")
        self.check(b'id,note\na,b,c\n', "invalid_csv")
        self.check(b'id,note\na,"unfinished\n', "invalid_csv")
        self.check(b'id,note\na,\xff\n', "invalid_csv")

    def test_native_field_limit_is_not_bad_csv(self):
        limit=csv.field_size_limit()
        for char in ("x", "\U0001f680"):
            for length in (limit, limit+1):
                target=self.root/"out.csv"
                with target.open("w", encoding="utf-8", newline="") as stream:
                    csv.writer(stream).writerows([["id","note"], ["a",char*length], ["b","ok"]])
                raw=target.read_bytes()
                for digest in (False,True):
                    art=dict(self.art)
                    if digest:
                        art["expected_sha256"]=hashlib.sha256(raw).hexdigest()
                    with self.subTest(char=char,length=length,digest=digest):
                        expected="ok" if length==limit else "csv_field_limit"
                        self.assertEqual(inspect_artifact(self.root,art,"input")[0],expected)
                        # Test only: independently prove the same bytes parse with a larger limit.
                        try:
                            csv.field_size_limit(limit+1)
                            with target.open(encoding="utf-8",newline="") as stream:
                                rows=list(csv.reader(stream,strict=True))
                            self.assertEqual(rows,[["id","note"],["a",char*length],["b","ok"]])
                            self.assertEqual(inspect_artifact(self.root,art,"input")[0],"ok")
                        finally:
                            csv.field_size_limit(limit)
                    self.assertEqual(target.read_bytes(),raw)

    def test_explicit_cli_field_limit_run_and_verify(self):
        limit=csv.field_size_limit()
        target=self.root/"contract.json"
        value="\U0001f680"*(limit+1)
        import io
        stream=io.StringIO(newline="")
        csv.writer(stream).writerows([["id","note"],["a",value],["b","ok"]])
        raw=stream.getvalue().encode("utf-8")
        target.write_text(json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[{
            **self.art,"expected_sha256":hashlib.sha256(raw).hexdigest()}]}]}))
        producer=self.root/"producer.py"
        producer.write_text("import csv,sys,pathlib\n"
                            "with (pathlib.Path(sys.argv[1])/'out.csv').open('w',newline='',encoding='utf8') as f:\n"
                            " csv.writer(f).writerows([['id','note'],['a',chr(0x1f680)*int(sys.argv[2])],['b','ok']])\n")
        program=[sys.executable,str(Path(__file__).with_name("batchreceipt.py"))]
        contract=["--contract",str(target)]
        def run(stage,flags):
            proc=subprocess.run(program+contract+["--stage",str(stage)]+flags+
                                ["--",sys.executable,str(producer),"{out}",str(limit+1)],
                                capture_output=True,text=True)
            return proc,json.loads(proc.stdout) if proc.stdout else None
        failed=self.root/"default"
        proc,report=run(failed,[])
        self.assertEqual(proc.returncode,1)
        self.assertEqual(report["producer_exit"],0)
        self.assertEqual(report["inputs"][0]["artifacts"][0]["status"],"csv_field_limit")
        stage=self.root/"raised"
        flags=["--csv-field-limit",str(limit+1)]
        proc,report=run(stage,flags)
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(report["csv_field_limit"],limit+1)
        self.assertTrue(report["inputs"][0]["artifacts"][0]["sha256_matches"])
        self.assertEqual((stage/"out.csv").read_bytes(),raw)
        for extra,code in (([],1),(flags,0)):
            proc=subprocess.run(program+["--verify-stage"]+contract+["--stage",str(failed)]+extra,
                                capture_output=True,text=True)
            self.assertEqual(proc.returncode,code,proc.stderr)
            r=json.loads(proc.stdout)
            self.assertFalse(r["producer_executed"])
            self.assertEqual(r["artifacts_match"],code==0)
            self.assertEqual((failed/"out.csv").read_bytes(),raw)
        # The portable build uses the same explicit limit and read-only path.
        app=self.root/"batchreceipt.pyz"
        subprocess.run([sys.executable,str(Path(__file__).with_name("scripts")/"build_zipapp.py"),
                        "--out",str(app)],check=True,capture_output=True)
        portable=subprocess.run([sys.executable,"-I",str(app),"--verify-stage"]+contract+
                                ["--stage",str(failed)]+flags,capture_output=True,text=True,
                                cwd=self.root)
        self.assertEqual(portable.returncode,0,portable.stderr)
        self.assertEqual(json.loads(portable.stdout)["csv_field_limit"],limit+1)
        self.assertEqual((failed/"out.csv").read_bytes(),raw)
        for i,bad in enumerate(("0","4194305","not-an-integer")):
            stage=self.root/("invalid"+str(i))
            proc,_=run(stage,["--csv-field-limit",bad])
            self.assertEqual(proc.returncode,2)
            self.assertFalse(stage.exists())
        with self.assertRaises(RuntimeError):
            with cli_csv_field_limit(limit+1):
                self.assertEqual(csv.field_size_limit(),limit+1)
                raise RuntimeError("fixture")
        self.assertEqual(csv.field_size_limit(),limit)

    def test_contract_validation(self):
        path=self.root/"contract.json"
        for patch in ({"expected_rows":True},{"expected_rows":-1},{"columns":["id","id"]},
                      {"columns":"id"},{"kind":"file"}):
            art={**self.art,**patch}
            path.write_text(json.dumps({"version":1,"inputs":[{"id":"a","artifacts":[art]}]}))
            with self.assertRaises(ContractError):
                load_contract(path)

    def test_successful_csv_producer_partial_receipt(self):
        path=self.root/"contract.json"
        spec=[{"id":"a","artifacts":[{**self.art,"path":"a.csv"}]},
              {"id":"b","artifacts":[{**self.art,"path":"b.csv"}]}]
        path.write_text(json.dumps({"version":1,"inputs":spec}))
        script = self.root/"producer.py"
        script.write_text("""import csv, sys
from pathlib import Path
out=Path(sys.argv[1])
for name, rows in [('a', [('id','note'),('001','line\\nbreak'),('002','ok')]),
                   ('b', [('id','note'),('003','only one')])]:
    with (out/(name+'.csv')).open('w',newline='',encoding='utf-8') as f:
        csv.writer(f).writerows(rows)
""")
        args=[sys.executable,str(Path(__file__).with_name("batchreceipt.py")),
              "--contract",str(path),"--stage",str(self.root/"stage"),"--",
              sys.executable,str(script),"{out}"]
        proc=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(proc.returncode,1)
        r=json.loads(proc.stdout)
        self.assertEqual(r["producer_exit"],0)
        self.assertEqual(r["retry_candidates"],["b"])
        self.assertEqual(r["inputs"][0]["artifacts"][0]["status"],"ok")
        self.assertEqual(r["inputs"][1]["artifacts"][0]["status"],"wrong_row_count")
