import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in
                         ("openpyxl", "pandas", "xlsxwriter")), "spreadsheet libraries required")
class WorkbookHandoffTest(unittest.TestCase):
    def test_value_association(self):
        from xlsx_sheet_handoff_replay import replay
        for case, row in replay().items():
            with self.subTest(case=case):
                self.assertEqual(row["row_count"], 2)
                self.assertEqual(row["sum"], 30)
                for check in ("xlsx_identifier_review", "csv_grain_review", "csv_identifier_review"):
                    self.assertEqual(row[check], 0)
                self.assertEqual(row["csv_exact_value_review"], 2 if case.endswith("positional") else 0)
