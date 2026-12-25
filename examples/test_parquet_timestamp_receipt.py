import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest

from parquet_timestamp_receipt import review, main


@unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional pyarrow dependency")
class ParquetReceiptTest(unittest.TestCase):
    def test_real_delivery_and_reordering(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        from parquet_timestamp_replay import table, VALUES, ALIGNED
        with tempfile.TemporaryDirectory() as temp:
            ref = Path(temp)/"source.csv"
            artifact = Path(temp)/"output.parquet"
            def run(values, candidate, options):
                with ref.open("w", newline="", encoding="utf-8") as stream:
                    writer=csv.writer(stream)
                    writer.writerow(["id","epoch_ns"])
                    writer.writerows((f"row-{i+1}",v) for i,v in enumerate(values))
                pq.write_table(candidate, artifact, **options)
                before = artifact.read_bytes()
                result = review(ref, artifact, key="id",epoch_column="epoch_ns",timestamp_column="timestamp")
                self.assertEqual(artifact.read_bytes(), before)
                return result
            self.assertTrue(run(VALUES,table(VALUES),{})["matched"])
            self.assertTrue(run(VALUES,table(VALUES).take([4,2,0,1,3]),{})["matched"])
            lossy=run(VALUES,table(VALUES),{"coerce_timestamps":"us","allow_truncated_timestamps":True})
            self.assertEqual([i["reference_row"] for i in lossy["issues"]],[1,2,3,5])
            self.assertTrue(run(ALIGNED,table(ALIGNED),{"coerce_timestamps":"us"})["matched"])
            missing=run(VALUES,table(VALUES).slice(0,4),{})
            self.assertEqual(missing["issues"],[{"reference_row":5,"status":"missing"}])
            extra = run(VALUES[:4],table(VALUES),{})
            self.assertEqual(extra["issues"], [{"parquet_row":5,"status":"extra"}])
            nullable = table(VALUES).set_column(1,"timestamp",
                pa.array([None]+VALUES[1:],type=pa.timestamp("ns",tz="UTC")))
            self.assertEqual(run(VALUES,nullable,{})["issues"],
                             [{"reference_row":1,"parquet_row":1,"status":"null_timestamp"}])
            with self.assertRaises(ValueError): run(VALUES,table(VALUES).take([0,0]),{})
            naive=table(VALUES).set_column(1,"timestamp",pa.array(VALUES, type=pa.timestamp("ns")))
            with self.assertRaises(ValueError): run(VALUES,naive,{})
            self.assertEqual(main([str(ref),str(artifact),"--key","id","--epoch-column","epoch_ns",
                                  "--timestamp-column","timestamp"]),2)
            artifact.write_bytes(b"not a parquet file")
            self.assertEqual(main([str(ref),str(artifact),"--key","id","--epoch-column","epoch_ns",
                                  "--timestamp-column","timestamp"]),2)
