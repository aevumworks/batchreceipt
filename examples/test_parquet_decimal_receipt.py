from decimal import Decimal
from importlib.util import find_spec
from pathlib import Path
import tempfile
import unittest

from parquet_decimal_receipt import review, source

VALUES=["9007199254740993.0000","123456789012345.6789","0.0001",
        "1.2000","-9007199254740993.0001","0.0000"]


class ParquetDecimalReceiptTest(unittest.TestCase):
    def test_reference_rejects_wrong_scale_precision_duplicate_negative_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"rows.csv"
            for content in ("a,1.20\n","a,-0.0000\n","a,01.0000\n",
                            "a,1000000000000000000000.0000\n","a,1.2000\na,1.2000\n"):
                p.write_text("id,amount\n"+content,encoding="utf-8")
                with self.assertRaises(ValueError):
                    source(p,"id","amount",25,4)

    @unittest.skipUnless(find_spec("pyarrow"),"optional PyArrow unavailable")
    def test_native_float_bridge_schema_and_exact_reordered(self):
        import pyarrow as pa
        import pyarrow.compute as pc
        import pyarrow.parquet as pq
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ref=root/"ref.csv"
            ids=[f"{i:03d}" for i in range(len(VALUES))]
            ref.write_text("id,amount\n"+"".join(f"{k},{v}\n" for k,v in zip(ids,VALUES)),encoding="utf-8")
            values=[Decimal(v) for v in VALUES];t=pa.decimal128(25,4)
            exact=pa.array(values,type=t)
            def check(name,keys,array):
                path=root/name
                pq.write_table(pa.table({"id":keys,"result":array}),path)
                return review(ref,path,key="id",expected_column="amount",decimal_column="result",precision=25,scale=4)
            good=check("exact.parquet",ids[::-1],pa.array(values[::-1],type=t))
            self.assertTrue(good["matched"])
            bridge=pc.cast(pa.array([float(v) for v in values]),t,safe=False)
            wrong=check("float.parquet",ids,bridge)
            self.assertTrue(wrong["schema_matches"])
            self.assertFalse(wrong["numeric_matches"])
            self.assertEqual([x["reference_row"] for x in wrong["issues"]],[1,2,5])
            scale=check("scale.parquet",ids,pc.cast(exact,pa.decimal128(26,5)))
            self.assertTrue(scale["numeric_matches"])
            self.assertFalse(scale["schema_matches"])
            wider=check("wider.parquet",ids,pc.cast(exact,pa.decimal128(27,4)))
            self.assertTrue(wider["numeric_matches"])
            self.assertFalse(wider["schema_matches"])
            missing=check("missing.parquet",ids[1:]+["extra"],pa.array([None,*values[2:],values[0]],type=t))
            self.assertEqual([x["status"] for x in missing["issues"]],["missing","null_decimal","extra"])
            with self.assertRaises(ValueError):
                check("duplicate.parquet",ids[:-1]+[ids[0]],exact)
