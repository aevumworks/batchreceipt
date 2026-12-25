import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec("pyarrow"), "optional pyarrow dependency")
class ParquetTimestampTest(unittest.TestCase):
    def test_real_serialization_resolution(self):
        from parquet_timestamp_replay import replay
        result = replay()
        for key, unit, changed, distinct in (
            ("native", "ns", 0, 5), ("lossy_us", "us", 4, 2), ("aligned_us", "us", 0, 5),
        ):
            with self.subTest(key=key):
                row=result[key]
                self.assertEqual(row["metadata_rows"], 5)
                self.assertEqual(row["decoded_rows"], 5)
                self.assertTrue(row["ids_match"])
                self.assertEqual(row["unit"], unit)
                self.assertEqual(row["changed_rows"], changed)
                self.assertEqual(row["distinct_timestamps"], distinct)
        self.assertEqual(result["strict_us"], {"write": "rejected"})
