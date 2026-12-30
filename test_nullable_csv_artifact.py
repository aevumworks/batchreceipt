import csv
from itertools import product
import hashlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.build_zipapp import build

from batchreceipt import (
    ContractError, cli_csv_field_limit, contract_from_csv, inspect_artifact,
    nullable_csv_rows, validate_contract,
)


class NullableBatchCSVTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.artifact = {"path": "result.csv", "kind": "csv", "columns": ["id", "note"],
                         "expected_rows": 2, "expected_null_counts": {"note": 1}}

    def inspect(self, raw, artifact=None, pinned=False):
        (self.root / "result.csv").write_bytes(raw)
        artifact = dict(self.artifact if artifact is None else artifact)
        if pinned:
            artifact["expected_sha256"] = hashlib.sha256(raw).hexdigest()
        return inspect_artifact(self.root, artifact, "a")[0]

    def test_old_structural_check_cannot_distinguish_null_and_empty(self):
        good = b'"id","note"\r\n"a",\r\n"b",""\r\n'
        wrong = b'"id","note"\r\n"a",""\r\n"b",""\r\n'
        old = {k: v for k, v in self.artifact.items() if k != "expected_null_counts"}
        for pinned in (False, True):
            with self.subTest(pinned=pinned):
                self.assertEqual(self.inspect(good, old, pinned), "ok")
                self.assertEqual(self.inspect(wrong, old, pinned), "ok")
                self.assertEqual(self.inspect(good, pinned=pinned), "ok")
                self.assertEqual(self.inspect(wrong, pinned=pinned), "wrong_null_count")

    def test_streaming_chunk_splits_and_embedded_newlines(self):
        raw = '"id","note"\r\n"a","甲,\r\nb""c"\r\n"b",\r\n'
        fixture = [["id", "note"], ["a", '甲,\r\nb"c'], ["b", None]]
        for chunk in (1, 2, 3, 5, 65536):
            class TinyRead(io.StringIO):
                def read(self, n=-1):
                    return super().read(min(chunk, n))
            self.assertEqual(list(nullable_csv_rows(TinyRead(raw))), fixture)
        self.assertEqual(self.inspect(raw.encode("utf-8")), "ok")

    def test_bulk_spans_every_single_cut_and_long_decoded_fields(self):
        values=(None,"","甲𠮷",'x"y',"a,\r\nb")
        def encode(value):
            return "" if value is None else '"'+value.replace('"','""')+'"'
        for ending in ("lf","crlf"):
            sep="\n" if ending=="lf" else "\r\n"
            for a,b in product(values,repeat=2):
                raw=encode(a)+","+encode(b)+sep
                for cut in range(1,len(raw)+1):
                    class Split:
                        def __init__(self): self.parts=iter((raw[:cut],raw[cut:]))
                        def read(self,n): return next(self.parts,"")
                    self.assertEqual(list(nullable_csv_rows(Split(),ending)),[[a,b]])
        field="𠮷"*65535+'"'
        raw='"'+field.replace('"','""')+'",\r\n'
        with cli_csv_field_limit(65536):
            self.assertEqual(list(nullable_csv_rows(io.StringIO(raw))),[[field,None]])
            with self.assertRaisesRegex(csv.Error,"field larger than field limit"):
                list(nullable_csv_rows(io.StringIO('"'+("𠮷"*65537)+'",\r\n')))

    def test_invalid_dialect_and_field_budget(self):
        for raw in (b'id,note\r\na,\r\nb,""\r\n', b'"id","note"\n"a",\n"b",""\n',
                    b'"id","note"\r\n"a","x\r\n', b'"id","note"\r\n"a",\r\n"b",""'):
            self.assertEqual(self.inspect(raw), "invalid_csv")
        with cli_csv_field_limit(10):
            raw = b'"id","note"\r\n"a","01234567890"\r\n"b",\r\n'
            self.assertEqual(self.inspect(raw), "csv_field_limit")
            self.assertEqual(self.inspect(raw, pinned=True), "csv_field_limit")

    def test_explicit_lf_native_chunk_boundaries_and_no_mixed_endings(self):
        raw = b'"id","note"\n"a","x\r\ny"\n"b",\n'
        artifact = {**self.artifact, "csv_record_ending": "lf"}
        self.assertEqual(self.inspect(raw, artifact), "ok")
        self.assertEqual(self.inspect(raw, artifact, pinned=True), "ok")
        self.assertEqual(self.inspect(raw), "invalid_csv")
        self.assertEqual(self.inspect(raw.replace(b'"id","note"\n', b'"id","note"\r\n'), artifact), "invalid_csv")
        class TinyRead(io.StringIO):
            def read(self, n=-1):
                return super().read(min(1, n))
        self.assertEqual(list(nullable_csv_rows(TinyRead(raw.decode()), "lf")),
                         [["id", "note"], ["a", "x\r\ny"], ["b", None]])

    def test_header_row_count_and_count_scope(self):
        self.assertEqual(self.inspect(b'"note","id"\r\n,"a"\r\n"","b"\r\n'), "wrong_header")
        self.assertEqual(self.inspect(b'"id","note"\r\n"a",\r\n'), "wrong_row_count")
        # Counting nulls is not a row-identity acceptance claim.
        swapped = b'"id","note"\r\n"a",""\r\n"b",\r\n'
        self.assertEqual(self.inspect(swapped), "ok")

    def test_wide_header_resolves_selected_counts_once(self):
        header=[f"column_{i}" for i in range(20000)]
        row=[None if i%2 else "" for i in range(len(header))]
        # Match the explicit dialect on all supported Python versions;
        # also check the native writer when QUOTE_NOTNULL is available.
        raw=(','.join('"'+name+'"' for name in header)+'\r\n'
             +','.join('' if value is None else '""' for value in row)+'\r\n')
        if hasattr(csv,"QUOTE_NOTNULL"):
            f=io.StringIO(newline="")
            writer=csv.writer(f,quoting=csv.QUOTE_NOTNULL)
            writer.writerow(header);writer.writerow(row)
            self.assertEqual(f.getvalue(),raw)
        art={"path":"result.csv","kind":"csv","columns":header,"expected_rows":1,
             "expected_null_counts":{header[i]:i%2 for i in reversed(range(len(header)))}}
        validate_contract({"version":1,"inputs":[{"id":"wide","artifacts":[art]}]})
        self.assertEqual(self.inspect(raw.encode(),art),"ok")
        wrong=dict(art,expected_null_counts={**art["expected_null_counts"],header[-1]:0})
        self.assertEqual(self.inspect(raw.encode(),wrong),"wrong_null_count")
        self.assertEqual(self.inspect(raw.encode(),dict(art,expected_null_counts={header[-1]:1})),"ok")

    def test_source_and_portable_retry_only_the_wrong_count(self):
        source = Path(__file__).resolve().parent
        app = self.root / "batchreceipt.pyz"
        app.write_bytes(build(source))
        plan = {"version": 1, "inputs": [
            {"id": "good", "artifacts": [{**self.artifact, "path": "good.csv"}]},
            {"id": "bad", "artifacts": [{**self.artifact, "path": "bad.csv"}]},
        ]}
        contract = self.root / "plan.json"
        contract.write_text(json.dumps(plan), encoding="utf-8")
        pin = hashlib.sha256(contract.read_bytes()).hexdigest()
        good = b'"id","note"\r\n"a",\r\n"b",""\r\n'
        bad = b'"id","note"\r\n"a",""\r\n"b",""\r\n'
        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    f"(p/'good.csv').write_bytes({good!r});(p/'bad.csv').write_bytes({bad!r})")
        for label, entry in (("source", source/"batchreceipt.py"), ("portable", app)):
            def run(*args):
                return subprocess.run([sys.executable, str(entry), *args],
                                      cwd=self.root, capture_output=True, text=True, timeout=30)
            receipt = run("--contract", "plan.json", "--require-contract-sha256", pin,
                          "--stage", label, "--exact-stage", "--", sys.executable, "-c", producer, "{out}")
            self.assertEqual(receipt.returncode, 1, receipt.stderr)
            report = json.loads(receipt.stdout)
            self.assertEqual(report["producer_exit"], 0)
            self.assertEqual(report["retry_candidates"], ["bad"])
            self.assertEqual(report["inputs"][1]["artifacts"][0]["status"], "wrong_null_count")
            (self.root / (label + ".json")).write_text(receipt.stdout, encoding="utf-8")
            selection = run("--select-retry-contract", "--contract", "plan.json", "--receipt",
                            label + ".json", "--require-contract-sha256", pin, "--out", label + "-retry.json")
            self.assertEqual(selection.returncode, 0, selection.stderr)
            self.assertFalse(json.loads(selection.stdout)["producer_executed"])
            self.assertEqual(json.loads((self.root / (label + "-retry.json")).read_text()),
                             {"version": 1, "inputs": plan["inputs"][1:]})

    def test_validation_and_compiler(self):
        def contract(art):
            return {"version": 1, "inputs": [{"id": "a", "artifacts": [art]}]}
        validate_contract(contract(self.artifact))
        invalid = [
            {**self.artifact, "expected_null_counts": {"note": True}},
            {**self.artifact, "expected_null_counts": {"note": -1}},
            {**self.artifact, "expected_null_counts": {"note": 3}},
            {**self.artifact, "expected_null_counts": {"missing": 0}},
            {**self.artifact, "expected_null_counts": {}},
            {**self.artifact, "columns": ["id"], "expected_null_counts": {"id": 1}},
            {**self.artifact, "kind": "file"},
            {**self.artifact, "csv_record_ending": "mixed"},
            {"path": "result.csv", "kind": "csv", "csv_record_ending": "lf"},
        ]
        for art in invalid:
            with self.subTest(art=art), self.assertRaises(ContractError):
                validate_contract(contract(art))
        table = self.root / "contract.csv"
        with table.open("w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([
                ["input_id", "path", "kind", "columns_json", "expected_rows",
                 "expected_null_counts_json", "csv_record_ending"],
                ["a", "result.csv", "csv", json.dumps(["id", "note"]), "2", '{"note":1}', "lf"],
            ])
        self.assertEqual(contract_from_csv(table), contract({**self.artifact, "csv_record_ending": "lf"}))


if __name__ == "__main__":
    unittest.main()
