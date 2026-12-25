import importlib.util
import unittest


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in
                         ("openpyxl", "pandas", "xlsxwriter")), "spreadsheet libraries required")
class WorkbookSelectionTest(unittest.TestCase):
    def test_positional_selection(self):
        from xlsx_sheet_selection_replay import replay
        rows = replay()
        for case, result in rows.items():
            with self.subTest(case=case):
                self.assertEqual(result["active_sheet"], "Current")
                self.assertEqual(result["default"]["count"], result["explicit"]["count"])
                self.assertEqual(result["default"]["sum"], result["explicit"]["sum"])
                self.assertEqual(result["explicit"]["ids"], ["Current-1", "Current-2"])
                self.assertEqual(result["default"]["ids"],
                                 ["Current-1", "Current-2"] if case == "current_first"
                                 else ["Archive-1", "Archive-2"])
        self.assertEqual(rows["hidden_archive_first"]["sheets"][0], ("Archive", "hidden"))
