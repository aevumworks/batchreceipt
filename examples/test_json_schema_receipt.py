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
