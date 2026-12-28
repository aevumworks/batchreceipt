import json
from pathlib import Path
import unittest
from examples.try_pptx_review import trial

class PresentationTrialTests(unittest.TestCase):
    def test_install_free_presentation_review(self):
        expected=json.loads(Path(__file__).with_name("try-pptx-review-observed.json").read_text(encoding="utf8"))
        observed=trial()
        self.assertEqual(observed,expected)
        self.assertEqual(observed["checks"],16)
        self.assertTrue(observed["originals_unchanged"])
