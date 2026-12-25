import contextlib
import io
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
