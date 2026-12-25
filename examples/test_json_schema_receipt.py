import importlib.util
import unittest
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from examples.json_schema_receipt import validate


@unittest.skipUnless(importlib.util.find_spec('jsonschema'),'optional jsonschema dependency')
class SchemaReceiptTests(unittest.TestCase):
    def test_intersection_is_not_union_or_overwrite(self):
        both={'allOf':[{'type':'object','properties':{'limit':{'type':['integer','null'],'minimum':0,'maximum':20}}},
                       {'type':'object','properties':{'limit':{'type':'integer','minimum':0,'maximum':20}}}]}
        for value,expected in [({},True),({'limit':None},False),({'limit':0},True),({'limit':20},True),({'limit':21},False)]:
            with self.subTest(value=value): self.assertEqual(validate(both,value)['valid'],expected)
        self.assertEqual(validate(both,{'limit':None})['failing_keyword'],'type')
        with self.assertRaises(ValueError): validate({'$ref':'https://example.invalid/schema'},None)

    def test_actual_batch_passes_structural_but_schema_rejects(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            t=Path(tmp); schema=t/'schema.json'; contract=t/'contract.json'; stage=t/'stage'
            schema.write_text(json.dumps({'allOf':[{'properties':{'limit':{'type':['integer','null']}}},{'properties':{'limit':{'type':'integer'}}}]}),encoding='utf-8')
            contract.write_text(json.dumps({'version':1,'inputs':[{'id':'a','artifacts':[{'path':'a.json','kind':'json'}]}]}),encoding='utf-8')
            run=subprocess.run([sys.executable,'batchreceipt.py','--contract',str(contract),'--stage',str(stage),'--',sys.executable,'-c','import pathlib,sys;pathlib.Path(sys.argv[1],"a.json").write_text(\'{"limit":null}\')','{out}'],cwd=root,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            artifact=stage/'a.json'; old=artifact.read_bytes()
            check=subprocess.run([sys.executable,'-m','examples.json_schema_receipt',str(schema),str(artifact)],cwd=root,capture_output=True,text=True)
            self.assertEqual(check.returncode,1,check.stderr)
            self.assertEqual(json.loads(check.stdout),{'valid':False,'failing_keyword':'type'})
            self.assertEqual(artifact.read_bytes(),old)

    def test_explicit_format_assertion_and_unavailable_checker(self):
        from unittest.mock import patch
        from jsonschema import Draft202012Validator
        schema = {"type": "object", "properties": {
            "date": {"type": "string", "format": "date"},
            "format": {"type": "string"}},
            "examples": [{"format": "example-only"}]}
        self.assertTrue(validate(schema, {"date": "2026-02-30"})["valid"])
        self.assertEqual(validate(schema, {"date": "2026-02-30"}, assert_formats=True),
                         {"valid": False, "failing_keyword": "format"})
        self.assertTrue(validate(schema, {"date": "2026-02-28", "format": "x"},
                                 assert_formats=True)["valid"])
        unknown = {"allOf": [{"format": "not-a-supported-format"}]}
        self.assertTrue(validate(unknown, "x")["valid"])
        with self.assertRaises(ValueError):
            validate(unknown, "x", assert_formats=True)
        checker = Draft202012Validator.FORMAT_CHECKER
        with patch.dict(checker.checkers, {}, clear=True):
            with self.assertRaises(ValueError):
                validate(schema, {"date": "2026-02-28"}, assert_formats=True)

    def test_format_cli_exit(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            schema, artifact = Path(temp)/"schema.json", Path(temp)/"artifact.json"
            artifact.write_text('"2026-02-30"', encoding="utf-8")
            schema.write_text('{"type":"string","format":"date"}', encoding="utf-8")
            def call(*flags):
                return subprocess.run([sys.executable, "-m", "examples.json_schema_receipt",
                                       str(schema), str(artifact), *flags],
                                      cwd=root, capture_output=True, text=True)
            self.assertEqual(call().returncode, 0)
            self.assertEqual(call("--assert-formats").returncode, 1)
            schema.write_text('{"format":"unknown"}', encoding="utf-8")
            self.assertEqual(call("--assert-formats").returncode, 2)
            self.assertEqual(artifact.read_text(encoding="utf-8"), '"2026-02-30"')
