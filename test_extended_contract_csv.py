import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import ContractError, contract_from_csv
from scripts.build_zipapp import build


SOURCE = Path(__file__).resolve().parent
HEADER = ["input_id", "path", "kind", "columns_json", "expected_rows",
          "identity_key", "expected_sha256"]


def write_table(path, rows, header=HEADER):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


class ExtendedContractCSVTests(unittest.TestCase):
    def test_compile_and_use_full_plan_from_standalone_app(self):
        with tempfile.TemporaryDirectory(prefix="batchreceipt-plan-") as tmp:
            root = Path(tmp) / "独立 工作"
            root.mkdir()
            approved_payload = b"OK"
            digest = hashlib.sha256(approved_payload).hexdigest()
            table = root / "plan.csv"
            write_table(table, [
                ["001", "a.json", "json", "", "", "id", ""],
                ["002", "b.csv", "csv", json.dumps(["id", "note,说明"], ensure_ascii=False), "2", "", ""],
                ["003", "c.jsonl", "jsonl", "", "0", "", ""],
                ["004", "d.bin", "file", "", "", "", digest],
            ])
            original = table.read_bytes()
            app = root / "batchreceipt.pyz"
            app.write_bytes(build(SOURCE))

            def run(*args):
                return subprocess.run([sys.executable, str(app), *args], cwd=root,
                                      capture_output=True, text=True, timeout=30)

            p = run("--compile-contract", "plan.csv", "--out", "contract.json")
            self.assertEqual(p.returncode, 0, p.stderr)
            contract = json.loads((root / "contract.json").read_text(encoding="utf-8"))
            self.assertEqual(contract["inputs"], [
                {"id": "001", "artifacts": [{"path": "a.json", "kind": "json", "identity_key": "id"}]},
                {"id": "002", "artifacts": [{"path": "b.csv", "kind": "csv",
                                              "columns": ["id", "note,说明"], "expected_rows": 2}]},
                {"id": "003", "artifacts": [{"path": "c.jsonl", "kind": "jsonl", "expected_rows": 0}]},
                {"id": "004", "artifacts": [{"path": "d.bin", "kind": "file", "expected_sha256": digest}]},
            ])
            payload = (root / "contract.json").read_bytes()
            pin = hashlib.sha256(payload).hexdigest()
            for case in ("ok", "wrong", "row_count"):
                json_text = json.dumps({"id": "wrong" if case == "wrong" else "001"})
                csv_text = {
                    "ok": 'id,"note,说明"\n1,x\n2,y\n',
                    "wrong": "id,changed\n1,x\n2,y\n",
                    "row_count": 'id,"note,说明"\n1,x\n',
                }[case]
                jsonl_bytes = b"{}\n" if case == "wrong" else b""
                file_bytes = b"NO" if case == "wrong" else approved_payload
                producer = (
                    "from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    f"(p/'a.json').write_text({json_text!r},encoding='utf-8');"
                    f"(p/'b.csv').write_text({csv_text!r},encoding='utf-8');"
                    f"(p/'c.jsonl').write_bytes({jsonl_bytes!r});"
                    f"(p/'d.bin').write_bytes({file_bytes!r})"
                )
                proc = run("--contract", "contract.json", "--require-contract-sha256", pin,
                           "--stage", case, "--exact-stage", "--", sys.executable, "-c", producer, "{out}")
                result = json.loads(proc.stdout)
                self.assertEqual(proc.returncode, 0 if case == "ok" else 1, proc.stderr)
                self.assertEqual(result["producer_exit"], 0)
                self.assertEqual(result["contract_sha256"], pin)
                self.assertEqual([row["artifacts"][0]["status"] for row in result["inputs"]], {
                    "ok": ["ok"] * 4,
                    "wrong": ["wrong_identity", "wrong_header", "wrong_row_count", "wrong_digest"],
                    "row_count": ["ok", "wrong_row_count", "ok", "ok"],
                }[case])
                self.assertEqual(result["retry_candidates"], {
                    "ok": [], "wrong": ["001", "002", "003", "004"], "row_count": ["002"]
                }[case])
            self.assertEqual(table.read_bytes(), original)
            self.assertEqual((root / "contract.json").read_bytes(), payload)
            self.assertEqual(run("--compile-contract", "plan.csv", "--out", "contract.json").returncode, 2)
            self.assertEqual((root / "contract.json").read_bytes(), payload)

    def test_optional_columns_allow_explicit_order_but_refuse_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            table = Path(tmp) / "plan.csv"
            for header in (["input_id", "path", "kind", "expected_rows"],
                           ["input_id", "path", "kind", "expected_rows", "columns_json"]):
                write_table(table, [["a", "a.csv", "csv", "0001"] + (['["a"]'] if len(header) == 5 else [])], header)
                self.assertEqual(contract_from_csv(table)["inputs"][0]["artifacts"][0]["expected_rows"], 1)
            for header in (["input_id", "path", "kind", "columns"],
                           ["input_id", "path", "kind", "expected_rows", "expected_rows"],
                           ["path", "input_id", "kind"]):
                write_table(table, [], header)
                with self.subTest(header=header), self.assertRaises(ContractError):
                    contract_from_csv(table)
            bad = [
                ["a", "a.csv", "csv", "", val, "", ""]
                for val in ("-1", "+1", "1.0", "1e3", " 1", "1 ", "１", "1"*20)
            ] + [
                ["a", "a.csv", "csv", value, "", "", ""]
                for value in ("null", "[]", '["x","x"]', '[" "]', "[1]", '{"x":1}', '["x"', "[NaN]")
            ] + [
                ["a", "a.json", "json", '["x"]', "", "", ""],
                ["a", "a.json", "json", "", "0", "", ""],
                ["a", "a.csv", "csv", "", "", "id", ""],
                ["a", "a.csv", "csv", "", "", "", "0"*63],
            ]
            for row in bad:
                write_table(table, [row])
                with self.subTest(row=row), self.assertRaises(ContractError):
                    contract_from_csv(table)
