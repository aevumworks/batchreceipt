import contextlib
import io
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from batchreceipt import ContractError, contract_from_csv, contract_main, load_contract


class ContractCSVTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.table = self.root / "table.csv"
        self.output = self.root / "contract.json"

    def write(self, rows):
        self.table.write_text("input_id,path,kind\n" + rows, encoding="utf-8-sig")

    def test_group_preserve_identity_and_comma(self):
        self.write('001,"results/中文,一.json",json\n002,foo.txt,file\n001,details.csv,csv\n')
        expected = contract_from_csv(self.table)
        self.assertEqual([x["id"] for x in expected["inputs"]], ["001", "002"])
        self.assertEqual(expected["inputs"][0]["artifacts"][0]["path"], "results/中文,一.json")
        self.assertEqual(len(expected["inputs"][0]["artifacts"]), 2)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(contract_main([str(self.table), "--out", str(self.output)]), 0)
        self.assertEqual(load_contract(self.output), expected["inputs"])

    def test_invalid_and_collision_before_write(self):
        for rows in ("a,A.json,json\nb,a.json,json\n", "a,../x,file\n",
                     "a,x,wrong\n", "a,x,file,extra\n", 'a,"unterminated,file\n'):
            self.write(rows)
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as err:
                    contract_main([str(self.table), "--out", str(self.output)])
            self.assertEqual(err.exception.code, 2)
            self.assertFalse(self.output.exists())
        self.write("a,Art/a,file\nb,art/b,file\n")
        with self.assertRaises(ContractError):
            contract_from_csv(self.table, strict_directory_names=True)

    def test_optional_digest_column_preserves_literal_ids_and_empty_cells(self):
        digest = hashlib.sha256(b"{}").hexdigest()
        self.table.write_text("input_id,path,kind,expected_sha256\n"
                              f"001,a.json,json,{digest}\n001,b.txt,file,\n",
                              encoding="utf-8-sig")
        expected = contract_from_csv(self.table)
        self.assertEqual(expected["inputs"], [{"id": "001", "artifacts": [
            {"path": "a.json", "kind": "json", "expected_sha256": digest},
            {"path": "b.txt", "kind": "file"}]}])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(contract_main([str(self.table), "--out", str(self.output)]), 0)
        self.assertEqual(load_contract(self.output), expected["inputs"])
        source = Path(__file__).resolve().parent
        for name, payload, status in (("same", b"{}", 0), ("swap", b"[]", 1)):
            producer = ("from pathlib import Path;import sys;p=Path(sys.argv[1]);"
                        f"(p/'a.json').write_bytes({payload!r});(p/'b.txt').touch()")
            proc = subprocess.run([sys.executable, str(source / "batchreceipt.py"),
                                   "--contract", str(self.output), "--stage", str(self.root / name),
                                   "--exact-stage", "--", sys.executable, "-c", producer, "{out}"],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, status, proc.stderr)
            result = json.loads(proc.stdout)
            artifacts = result["inputs"][0]["artifacts"]
            self.assertEqual(result["retry_candidates"], ["001"] if status else [])
            self.assertEqual(artifacts[0]["sha256_matches"], not status)
            self.assertNotIn("sha256_matches", artifacts[1])

    def test_optional_digest_column_rejects_malformed_rows_before_output(self):
        for row in ("a,a,file", "a,a,file,,", "a,a,file, ",
                    "a,a,file," + "A"*64, "a,a,file," + "0"*63,
                    "a,a,file," + "g"*64):
            with self.subTest(row=row):
                self.table.write_text("input_id,path,kind,expected_sha256\n" + row + "\n")
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    contract_main([str(self.table), "--out", str(self.output)])
                self.assertFalse(self.output.exists())

    def test_existing_output_never_replaced(self):
        self.write("a,a.json,json\n")
        self.output.write_text("keep")
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                contract_main([str(self.table), "--out", str(self.output)])
        self.assertEqual(self.output.read_text(), "keep")

    def test_compiled_contract_runs_actual_producer(self):
        self.write("a,a.json,json\nb,b.json,json\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(contract_main([str(self.table), "--out", str(self.output)]), 0)
        source = Path(__file__).resolve().parent
        proc = subprocess.run([sys.executable, str(source / "batchreceipt.py"),
                               "--contract", str(self.output), "--stage", str(self.root / "out"),
                               "--", sys.executable, str(source / "fixture.py"), "{out}", "partial"],
                              capture_output=True, text=True)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(json.loads(proc.stdout)["retry_candidates"], ["b"])


if __name__ == "__main__":
    unittest.main()
