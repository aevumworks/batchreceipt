import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import ContractError, retry_selection, validate_contract
from scripts.build_zipapp import build

SOURCE = Path(__file__).resolve().parent


class RetrySelectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="batchreceipt-selection-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.app = self.root / "batchreceipt.pyz"
        self.app.write_bytes(build(SOURCE))
        self.original = self.root / "original.json"
        self.plan = {"version": 1, "inputs": [
            {"id": "001", "artifacts": [{"path": "a.json", "kind": "json", "identity_key": "id"}]},
            {"id": "002", "artifacts": [
                {"path": "b.json", "kind": "json", "identity_key": "id"},
                {"path": "b.csv", "kind": "csv", "columns": ["id"], "expected_rows": 1},
            ]},
            {"id": "003", "artifacts": [{"path": "c.bin", "kind": "file",
                                       "expected_sha256": hashlib.sha256(b"OK").hexdigest()}]},
        ]}
        self.original.write_text(json.dumps(self.plan), encoding="utf-8")
        self.pin = hashlib.sha256(self.original.read_bytes()).hexdigest()
        self.receiptfile = self.root / "receipt.json"
        self.selected = self.root / "selected.json"

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(self.app), *args], cwd=self.root,
                              capture_output=True, text=True, timeout=30)

    def failed_receipt(self):
        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    "(p/'a.json').write_text('{\"id\":\"001\"}');"
                    "(p/'b.json').write_text('{\"id\":\"002\"}');"
                    "(p/'c.bin').write_bytes(b'NO')")
        result = self.run_cli("--contract", "original.json", "--require-contract-sha256", self.pin,
                              "--stage", "original-out", "--exact-stage", "--", sys.executable,
                              "-c", producer, "{out}")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.receiptfile.write_text(result.stdout, encoding="utf-8")
        receipt = json.loads(result.stdout)
        self.assertEqual(receipt["retry_candidates"], ["002", "003"])
        return receipt

    def test_select_whole_inputs_and_separate_synthetic_producer(self):
        self.failed_receipt()
        original = self.original.read_bytes()
        receipt_bytes = self.receiptfile.read_bytes()
        args = ("--select-retry-contract", "--contract", "original.json", "--receipt", "receipt.json",
                "--require-contract-sha256", self.pin, "--out", "selected.json")
        proc = self.run_cli(*args)
        self.assertEqual(proc.returncode, 0, proc.stdout)
        selected = json.loads(self.selected.read_text(encoding="utf-8"))
        self.assertEqual(selected, {"version": 1, "inputs": self.plan["inputs"][1:]})
        summary = json.loads(proc.stdout)
        self.assertFalse(summary["producer_executed"])
        self.assertFalse(summary["retry_authorized"])
        self.assertEqual(summary["selected_input_ids"], ["002", "003"])
        self.assertEqual(summary["receipt_sha256"], hashlib.sha256(receipt_bytes).hexdigest())
        self.assertEqual(summary["selected_contract_sha256"], hashlib.sha256(self.selected.read_bytes()).hexdigest())
        self.assertEqual(self.original.read_bytes(), original)
        self.assertEqual(self.receiptfile.read_bytes(), receipt_bytes)
        self.assertFalse((self.root / "second-out").exists())
        producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                    "(p/'b.json').write_text('{\"id\":\"002\"}');"
                    "(p/'b.csv').write_text('id\\n002\\n');(p/'c.bin').write_bytes(b'OK')")
        # Separate explicit synthetic producer run; planner never invokes it.
        completed = self.run_cli("--contract", "selected.json", "--require-contract-sha256",
                                 summary["selected_contract_sha256"], "--stage", "second-out",
                                 "--exact-stage", "--", sys.executable, "-c", producer, "{out}")
        self.assertEqual(completed.returncode, 0, completed.stdout)
        self.assertEqual((self.root / "original-out/c.bin").read_bytes(), b"NO")
        self.assertFalse((self.root / "original-out/b.csv").exists())
        self.assertEqual(self.run_cli(*args).returncode, 2)
        self.assertEqual(json.loads(self.selected.read_text()), selected)

    def test_refuse_ambiguous_receipt_or_inconsistent_selection(self):
        receipt = self.failed_receipt()
        inputs = validate_contract(self.plan)
        mutations = [
            lambda r: r.update(contract_sha256="0"*64),
            lambda r: r.update(producer_exit=7),
            lambda r: r.update(producer_timed_out=True),
            lambda r: r.update(launch_error="OSError"),
            lambda r: r.update(ok=True),
            lambda r: r.update(retry_candidates=[]),
            lambda r: r.update(retry_candidates=["003", "002"]),
            lambda r: r["inputs"].pop(0),
            lambda r: r["inputs"][1]["artifacts"].pop(),
            lambda r: r["inputs"][1]["artifacts"][1].update(path="bogus.csv"),
            lambda r: r["inputs"][1].update(ok=True),
            lambda r: r["inputs"][1]["artifacts"][1].update(status="inventory_unavailable"),
            lambda r: r["stage_inventory"].update(complete=False),
            lambda r: r["stage_inventory"].update(missing_files=[]),
            lambda r: r["stage_inventory"].update(unexpected_files=["extra"]),
            lambda r: r["stage_inventory"].update(observed_regular_count=4),
            lambda r: r.update(file_identities={"complete": False}),
        ]
        for index, mutate in enumerate(mutations):
            value = copy.deepcopy(receipt)
            mutate(value)
            with self.subTest(case=index), self.assertRaises(ContractError):
                retry_selection(inputs, value, self.pin)
        self.receiptfile.write_text('{"version":1,"version":1}', encoding="utf-8")
        denied = self.run_cli("--select-retry-contract", "--contract", "original.json",
                              "--receipt", "receipt.json", "--require-contract-sha256", self.pin,
                              "--out", "selected.json")
        self.assertEqual(denied.returncode, 2)
        self.assertFalse(self.selected.exists())

    def test_read_only_recovery_uses_whole_inputs_and_rechecks_original(self):
        self.failed_receipt()
        first = self.root / "original-out"
        second = self.root / "recovered"
        second.mkdir()
        (second / "b.json").write_text('{"id":"002"}', encoding="utf-8")
        (second / "b.csv").write_text("id\n002\n", encoding="utf-8")
        (second / "c.bin").write_bytes(b"OK")
        args = ("--verify-recovery", "--contract", "original.json", "--receipt", "receipt.json",
                "--require-contract-sha256", self.pin, "--original-stage", "original-out",
                "--recovered-stage", "recovered")

        def check(code):
            observed = self.run_cli(*args)
            self.assertEqual(observed.returncode, code, observed.stdout)
            report = json.loads(observed.stdout)
            self.assertFalse(report["producer_executed"])
            self.assertEqual(report["artifacts_match"], code == 0)
            self.assertNotIn("producer_exit", report)
            self.assertNotIn("ok", report)
            return report

        def snapshot():
            return {p.relative_to(self.root).as_posix(): p.read_bytes()
                    for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        report = check(0)
        self.assertEqual([r["source_stage"] for r in report["inputs"]],
                         ["original", "recovered", "recovered"])
        self.assertEqual(report["unmatched_inputs"], [])
        self.assertEqual(snapshot(), before)
        # A previously accepted original input can become invalid.
        (first / "a.json").write_text('{"id":"wrong"}', encoding="utf-8")
        self.assertEqual(check(1)["unmatched_inputs"], ["001"])
        (first / "a.json").write_text('{"id":"001"}', encoding="utf-8")
        # Do not mix an old passing artifact with a partial recovered input.
        (second / "b.json").unlink()
        self.assertEqual(check(1)["unmatched_inputs"], ["002"])
        self.assertTrue((first / "b.json").exists())
        (second / "b.json").write_text('{"id":"002"}', encoding="utf-8")
        (second / "extra").touch()
        self.assertEqual(check(1)["recovered_inventory"]["unexpected_files"], ["extra"])
        (second / "extra").unlink()
        self.assertTrue(check(0)["stage_identities_stable"])
        same = list(args)
        same[-1] = "original-out"
        self.assertEqual(self.run_cli(*same).returncode, 2)
        nested = first / "nested"
        nested.mkdir()
        same[-1] = "original-out/nested"
        self.assertEqual(self.run_cli(*same).returncode, 2)

    def test_selected_byte_roster_is_bound_to_passing_source_reads(self):
        self.failed_receipt()
        original = self.root / "original-out"
        second = self.root / "recovered"
        second.mkdir()
        # Both JSONs pass identity; only the recovered bytes may enter the roster.
        (second / "b.json").write_bytes(b'{"id":"002","note":"recovered"}')
        (second / "b.csv").write_bytes(b"\xef\xbb\xbfid\r\n002\r\n")
        (second / "c.bin").write_bytes(b"OK")
        args = ("--verify-recovery", "--contract", "original.json", "--receipt", "receipt.json",
                "--require-contract-sha256", self.pin, "--original-stage", "original-out",
                "--recovered-stage", "recovered")
        def snapshot():
            return {p.relative_to(self.root).as_posix(): p.read_bytes()
                    for p in self.root.rglob("*") if p.is_file()}
        def check(code):
            before = snapshot()
            run = self.run_cli(*args, "--include-byte-roster")
            self.assertEqual(run.returncode, code, run.stdout + run.stderr)
            self.assertEqual(snapshot(), before)
            report = json.loads(run.stdout)
            self.assertTrue(all("observed_sha256" not in a
                                for r in report["inputs"] for a in r["artifacts"]))
            return report
        result = check(0)
        roster = result["selected_byte_roster"]
        expected = []
        for ident, stage, names in (("001", original, ["a.json"]),
                                    ("002", second, ["b.json", "b.csv"]),
                                    ("003", second, ["c.bin"])):
            for name in names:
                raw = (stage / name).read_bytes()
                expected.append({"input_id": ident, "source_stage": stage.name.replace("original-out", "original"),
                                 "path": name, "size": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        self.assertEqual(roster, expected)
        self.assertNotEqual(roster[1]["sha256"], hashlib.sha256((original / "b.json").read_bytes()).hexdigest())
        self.assertNotIn("selected_byte_roster", json.loads(self.run_cli(*args).stdout))
        for name in ("b.csv", "b.json"):
            path = second / name
            raw = path.read_bytes()
            path.unlink()
            self.assertIsNone(check(1)["selected_byte_roster"])
            path.write_bytes(raw)
        (second / "extra").touch()
        self.assertIsNone(check(1)["selected_byte_roster"])
        (second / "extra").unlink()
        (second / "c.bin").write_bytes(b"NO")
        self.assertIsNone(check(1)["selected_byte_roster"])
        (second / "c.bin").write_bytes(b"OK")
        self.assertEqual(check(0)["selected_byte_roster"], expected)
