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

    @unittest.skipUnless(shutil.which("jq"), "jq not installed")
    def test_generic_json_stream_success_is_not_jsonl_delivery(self):
        rows = [{"id": "a", "note": "x\u0085y\u2028z\u2029w"},
                {"id": "b", "note": "普通"}]
        a, b = [json.dumps(row, ensure_ascii=False).encode("utf-8") for row in rows]
        cases = {
            "lf": a+b"\n"+b+b"\n",
            "crlf": a+b"\r\n"+b+b"\r\n",
            "no_final_lf": a+b"\n"+b,
            "blank": a+b"\n\n"+b+b"\n",
            "same_line": a+b" "+b+b"\n",
            "cr_only": a+b"\r"+b+b"\r",
        }
        for content in cases.values():
            proc = subprocess.run(["jq", "-c", "."], input=content,
                                  capture_output=True, timeout=10)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual([json.loads(line) for line in proc.stdout.split(b"\n")[:-1]], rows)

        contract = self.root / "framing.json"
        contract.write_text(json.dumps({
            "version": 1, "inputs": [{"id": key, "artifacts": [
                {"path": key+".jsonl", "kind": "jsonl", "expected_rows": 2}
            ]} for key in cases]}), encoding="utf-8")
        producer = self.root / "framing_producer.py"
        producer.write_text(
            "from pathlib import Path\nimport sys\n"
            "root = Path(sys.argv[1])\n"
            "for key, content in " + repr(cases) + ".items():\n"
            "    (root / (key + '.jsonl')).write_bytes(content)\n", encoding="utf-8")
        stage = self.root / "stage"
        proc = subprocess.run([
            sys.executable, str(Path(__file__).with_name("batchreceipt.py")),
            "--contract", str(contract), "--stage", str(stage), "--",
            sys.executable, str(producer), "{out}"
        ], capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 1, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["producer_exit"], 0)
        self.assertEqual(report["retry_candidates"], ["blank", "same_line", "cr_only"])
        self.assertEqual([row["artifacts"][0]["status"] for row in report["inputs"]],
                         ["ok"]*3+["invalid_jsonl"]*3)
        self.assertEqual({key: (stage/(key+".jsonl")).read_bytes() for key in cases}, cases)

    def test_reused_decoder_preserves_late_record_failures(self):
        from batchreceipt import inspect_jsonl_stream, valid_record_identity
        import io
        baseline='{"custom_id":"001","payload":{"value":[1,2]}}\n'
        endings=[
            ('{"custom_id":"002","payload":{"value":3}}',"ok"),
            ('{"custom_id":"002","payload":{"a":1,"a":2}}',"invalid_jsonl"),
            ('{"custom_id":"002","payload":{"a":NaN}}',"invalid_jsonl"),
            ('{"custom_id":"002"} {"custom_id":"003"}',"invalid_jsonl"),
            ('{"custom_id":"001"}',"wrong_jsonl_ids"),
            ('{"custom_id":"\\ud800"}',"wrong_jsonl_ids"),
            ('\ufeff{"custom_id":"002"}',"invalid_jsonl"),
            ('\t {"custom_id":"002"}\r\n',"ok"),
        ]
        art={**self.art,"jsonl_identity_key":"custom_id","expected_jsonl_ids":["001","002"]}
        for suffix,want in endings:
            with self.subTest(suffix=suffix):
                self.assertEqual(inspect_jsonl_stream(io.StringIO(baseline+suffix),art),want)
        self.assertEqual(inspect_jsonl_stream([baseline.encode(),b'{"custom_id":"002"}'],art),"ok")
        for s in (""," ","x","\u0085","\u2028","é","e\u0301","😀","\ud800","a\udfff",*(chr(i) for i in range(128))):
            self.assertEqual(valid_record_identity(s), bool(s.strip()) and
                             not any(0xD800<=ord(c)<=0xDFFF for c in s))
