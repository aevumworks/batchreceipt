import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import sys
import subprocess
import shutil

from batchreceipt import ContractError, inspect_artifact, load_contract


class JSONLArtifactTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.art={"path":"out.jsonl","kind":"jsonl","expected_rows":2}

    def check(self, content, expected, art=None):
        (self.root/"out.jsonl").write_bytes(content)
        self.assertEqual(inspect_artifact(self.root,self.art if art is None else art,"a")[0],expected)

    def test_lf_not_unicode_line_separators(self):
        data='{"note":"a\u0085b\u2028c\u2029d"}\r\nnull'.encode("utf-8")
        self.assertEqual(len(data.decode().splitlines()),5)
        self.check(data,"ok")

    def test_empty_record_contract_and_count(self):
        self.check(b"","wrong_row_count")
        self.check(b"","ok",{**self.art,"expected_rows":0})
        self.check(b"","empty",{"path":"out.jsonl","kind":"jsonl"})
        self.check(b"null\n","wrong_row_count")
        self.check(b"null\ntrue\n","ok")
        self.check(b"null\ntrue\nfalse","wrong_row_count")

    def test_reject_malformed_blank_duplicate_and_non_json_values(self):
        for data in (b"null\n\n",b'{"id":1,"id":2}\nnull', b"null\nNaN",
                     b'null\n{"a":', b'null\n"\xff"', b"\xef\xbb\xbfnull\nnull",
                     b"null\rtrue", b"null true",b"null\n   "):
            with self.subTest(data=data):
                self.check(data,"invalid_jsonl")

    def test_contract_fields_are_scoped(self):
        p=self.root/"contract.json"
        for patch in ({"expected_rows":True},{"expected_rows":-1},{"identity_key":"id"},
                      {"columns":["id"]},{"kind":"file"}):
            p.write_text(json.dumps({"version":1,"inputs":[{"id":"x","artifacts":[{**self.art,**patch}]}]}))
            with self.assertRaises(ContractError):
                load_contract(p)
        p.write_text(json.dumps({"version":1,"inputs":[{"id":"x","artifacts":[self.art]}]}))
        self.assertEqual(load_contract(p)[0]["artifacts"],[self.art])

    def test_actual_cli_receipt_for_partial_success(self):
        p=self.root/"contract.json"
        p.write_text(json.dumps({"version":1,"inputs":[{"id":i,"artifacts":[{**self.art,"path":i+".jsonl"}]}
                                                       for i in ("a","b","c")]}))
        script=self.root/"producer.py"
        script.write_text('''from pathlib import Path
import sys
d=Path(sys.argv[1])
(d/"a.jsonl").write_bytes('{"note":"a\\u2028b"}\\nnull\\n'.encode("utf-8"))
(d/"b.jsonl").write_bytes(b"null\\n")
(d/"c.jsonl").write_bytes(b'null\\n{"unfinished":')
''',encoding="utf-8")
        args=[sys.executable,str(Path(__file__).with_name("batchreceipt.py")),"--contract",str(p),
              "--stage",str(self.root/"stage"),"--",sys.executable,str(script),"{out}"]
        proc=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(proc.returncode,1,proc.stderr)
        r=json.loads(proc.stdout)
        self.assertEqual(r["producer_exit"],0)
        self.assertEqual(r["retry_candidates"],["b","c"])
        self.assertEqual([v["artifacts"][0]["status"] for v in r["inputs"]],
                         ["ok","wrong_row_count","invalid_jsonl"])

    @unittest.skipUnless(shutil.which("jq"),"jq not installed")
    def test_actual_jq_export_preserves_unicode_inside_lf_records(self):
        source=self.root/"source.jsonl"
        rows=[{"note":"one\u2028two"},{"note":"x\u0085y\u2029z"},{"note":"end"}]
        source.write_bytes("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows).encode("utf-8"))
        data=subprocess.check_output(["jq","-c",".",str(source)])
        self.assertEqual([json.loads(line) for line in data.decode("utf-8").split("\n") if line],rows)
        self.assertEqual(len(data.decode("utf-8").splitlines()),6)
        self.check(data,"ok",{**self.art,"expected_rows":3})
