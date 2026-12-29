import unittest


class NullableProducerTests(unittest.TestCase):
    def test_native_arrow_and_pandas_null_policy(self):
        try:
            import pyarrow
            import pandas
        except ImportError:
            self.skipTest("optional native Arrow and pandas unavailable")
        from examples.nullable_csv_producer_replay import replay
        cases = replay()["cases"]
        self.assertEqual(cases, [
            {"producer": "arrow", "records": 100, "exact_rows": 100,
             "null_counts": {"left": 10, "right": 10}, "ordinary_verdict": "ok",
             "declared_null_count_verdict": "ok", "wrong_line_ending_verdict": "invalid_csv"},
            {"producer": "pandas", "records": 100, "exact_rows": 81,
             "null_counts": {"left": 0, "right": 0}, "ordinary_verdict": "ok",
             "declared_null_count_verdict": "wrong_null_count", "wrong_line_ending_verdict": "invalid_csv"},
        ])


if __name__ == "__main__":
    unittest.main()
