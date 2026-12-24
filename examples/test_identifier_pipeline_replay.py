import importlib.util
import unittest
from identifier_pipeline_replay import replay


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ('pandas','openpyxl','tabulate','markdown_it')),
                     'optional spreadsheet replay dependencies')
class IdentifierPipelineTests(unittest.TestCase):
    def test_each_leg_can_pass_while_other_fails(self):
        result = replay()
        self.assertEqual(result['coerced_intermediate'], {
            'csv_to_xlsx_review_rows_by_column': {'ID': 3, 'Region': 2},
            'xlsx_to_markdown_review_rows': 0, 'csv_to_rendered_table_review_rows': 3,
        })
        self.assertEqual(result['coerced_export'], {
            'csv_to_xlsx_review_rows_by_column': {'ID': 0, 'Region': 0},
            'xlsx_to_markdown_review_rows': 3, 'csv_to_rendered_table_review_rows': 3,
        })
        self.assertEqual(result['literal_control'], {
            'csv_to_xlsx_review_rows_by_column': {'ID': 0, 'Region': 0},
            'xlsx_to_markdown_review_rows': 0, 'csv_to_rendered_table_review_rows': 0,
        })


if __name__ == '__main__':
    unittest.main()
