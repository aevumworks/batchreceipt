import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.pdf_actualtext_reader_replay import EXPECTED,RAW_PREFIX,SHA,phrase_evidence,pin


class ActualTextReplayTests(unittest.TestCase):
    def test_nonempty_and_expected_substring_are_not_sufficient(self):
        for text,expected,raw,matched in (
                ("",False,False,False),(RAW_PREFIX+".",False,True,False),
                (EXPECTED,True,False,True),(RAW_PREFIX+EXPECTED,True,True,False)):
            result=phrase_evidence(text)
            self.assertEqual((result["expected_phrase"],result["raw_ocr_prefix"],result["selected_phrase_matches"]),
                             (expected,raw,matched))
            self.assertEqual(result["nonempty"],bool(text))

    def test_reference_requires_exact_pinned_bytes(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"unrelated.pdf"
            path.write_bytes(b"%PDF-1.7\n")
            with self.assertRaises(ValueError):pin(path)


    def test_frozen_named_reader_observation_shape(self):
        report=json.loads(Path(__file__).with_name("pdf-actualtext-reader-observed.json").read_text(encoding="utf8"))
        self.assertEqual(report["sha256"],SHA)
        self.assertEqual(report["declared_tag_replacement"],{"actualtext_nodes":1,"correct_span_nodes":1})
        self.assertTrue(report["same_document_pdfium_pair_matches"])
        self.assertTrue(report["same_document_poppler_structure_matches"])
        self.assertEqual([name for name,r in report["readers"].items() if r["selected_phrase_matches"]],
                         ["pymupdf_default"])
        for values in report["readers"].values():
            self.assertTrue(values["nonempty"])
            self.assertEqual(values["selected_phrase_matches"],
                             values["expected_phrase"] and not values["raw_ocr_prefix"])
