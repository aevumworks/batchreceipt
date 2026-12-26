import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

PROGRAM = Path(__file__).resolve().with_name("batchreceipt.py")


class ValidateContractTests(unittest.TestCase):
    def validate(self, payload, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            contract = root / "private plan.json"
            data = payload if isinstance(payload, str) else json.dumps(payload)
            contract.write_text(data, encoding="utf-8")
            result = subprocess.run([sys.executable, PROGRAM, "--validate-contract", contract, *flags],
                                    cwd=root, capture_output=True, text=True, timeout=15)
            self.assertEqual(list(root.iterdir()), [contract])
            self.assertEqual(contract.read_text(encoding="utf-8"), data)
            return result

    def test_counts_only_no_delivery_claim(self):
        payload = {"version": 1, "inputs": [
            {"id": "PRIVATE-1", "artifacts": [{"path": "资料/secret.json", "kind": "json"},
                                             {"path": "资料/text.txt"}]},
            {"id": "PRIVATE-2", "artifacts": [{"path": "资料/results.csv", "kind": "csv"}]}]}
        p = self.validate(payload)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), {"version": 1, "phase": "contract_preflight",
                         "contract_valid": True, "inputs": 2, "artifacts": 3,
                         "artifact_kinds": {"json": 1, "file": 1, "csv": 1},
                         "strict_directory_names": False})
        self.assertNotIn("PRIVATE", p.stdout)
        self.assertNotIn("secret", p.stdout)

    def test_invalid_contract_and_optional_directory_policy(self):
        ambiguous = {"version": 1, "inputs": [
            {"id": "a", "artifacts": [{"path": "Dir/a.txt"}]},
            {"id": "b", "artifacts": [{"path": "dir/b.txt"}]}]}
        self.assertEqual(self.validate(ambiguous).returncode, 0)
        for payload, flags in (
            (ambiguous, ["--strict-directory-names"]),
            ({"version":1,"inputs":[{"id":"a","artifacts":[{"path":"A.txt"},{"path":"a.txt"}]}]}, []),
            ('{"version":1,"version":1,"inputs":[]}', []),
            ({"version":1,"inputs":[{"id":"a","artifacts":[{"path":"NUL .txt"}]}]}, []),
            ("{", []),
        ):
            with self.subTest(payload=payload,flags=flags):
                p=self.validate(payload,*flags)
                self.assertEqual(p.returncode,2,p.stderr)
                self.assertFalse(json.loads(p.stdout)["contract_valid"])

    def test_producer_arguments_refused(self):
        payload={"version":1,"inputs":[{"id":"a","artifacts":[{"path":"a.txt"}]}]}
        p=self.validate(payload,"--",sys.executable,"-c","raise SystemExit(9)")
        self.assertEqual(p.returncode,2)
