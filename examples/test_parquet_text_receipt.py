from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

from parquet_text_receipt import review, source


class ParquetTextReceiptTests(unittest.TestCase):
    def test_reference_disallows_implicit_coercion_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"reference.json"
            for raw in ('[{"id":"a","text":0}]','[{"id":"a","text":null,"text":""}]',
                        '[{"id":"a","text":null},{"id":"a","text":""}]',
                        '[{"id":"a","text":"\\ud800"}]','[{"id":"a"}]'):
                p.write_text(raw,encoding="utf-8")
                with self.assertRaises(ValueError):
                    source(p,"id","text")

    @unittest.skipUnless(find_spec("pyarrow"),"optional PyArrow unavailable")
    def test_native_csv_null_quoting_and_parquet(self):
        import pyarrow as pa
        import pyarrow.csv as pc
        import pyarrow.parquet as pq
        raw=b'id,text\n001,\n002,""\n003,NULL\n004,"NULL"\n005,NA\n006,"  "\n'
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); ref=root/"reference.json"
            approved=[None,"",None,"NULL","NA","  "]
            ref.write_text(json.dumps([{"id":f"{i+1:03d}","text":v} for i,v in enumerate(approved)]),encoding="utf-8")
            def check(table,name):
                path=root/(name+".parquet");pq.write_table(table,path)
                return review(ref,path,key="id",field="text")
            results=[]
            for allow,quoted in ((False,False),(True,True),(True,False)):
                table=pc.read_csv(pa.BufferReader(raw),convert_options=pc.ConvertOptions(
                    column_types={"id":pa.string(),"text":pa.string()},null_values=["","NULL"],
                    strings_can_be_null=allow,quoted_strings_can_be_null=quoted))
                self.assertEqual(table.num_rows,6)
                self.assertEqual(table.schema.field("text").type,pa.string())
                results.append(check(table,str((allow,quoted))))
                if allow and not quoted:
                    self.assertTrue(check(table.take([5,4,3,2,1,0]),"reordered")["matched"])
            self.assertEqual([r["matched"] for r in results],[False,False,True])
            self.assertEqual([x["reference_row"] for x in results[0]["issues"]],[1,3])
            self.assertEqual([x["reference_row"] for x in results[1]["issues"]],[2,4])
            script=Path(__file__).with_name("parquet_text_receipt.py")
            for name,code in (("reordered",0),("(False, False)",1),("absent",2)):
                proc=subprocess.run([sys.executable,str(script),str(ref),str(root/(name+".parquet")),
                                     "--key","id","--field","text"],capture_output=True,text=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["matched"],{0:True,1:False,2:None}[code])
            bad=pa.table({"id":["002","003","004","005","006","extra"],
                          "text":["different",None,"NULL","NA","  ",""]})
            self.assertEqual([x["status"] for x in check(bad,"bad")["issues"]],["missing","text_mismatch","extra"])
            with self.assertRaises(ValueError):
                check(pa.table({"id":["001","001"],"text":["",None]}),"duplicate")
            with self.assertRaises(ValueError):
                check(pa.table({"id":["001"],"text":[1]}),"numeric")
