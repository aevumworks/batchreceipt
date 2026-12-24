import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys
import subprocess

from batchreceipt import ContractError, inspect_artifact, load_contract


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
