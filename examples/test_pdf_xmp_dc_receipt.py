import unittest
from examples.pdf_xmp_dc_receipt import inspect_packet,review_packet,RDF,DC


class XmpRosterTest(unittest.TestCase):
    def test_attribute_and_structure_distinct(self):
        raw=b'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/"><rdf:Description rdf:about="" dc:title="old"><dc:title><rdf:Alt><rdf:li xml:lang="x-default">new</rdf:li></rdf:Alt></dc:title></rdf:Description></rdf:RDF>'
        obs=inspect_packet(raw)
        self.assertEqual(obs["multiple_representation_keys"],[["","title"]])
        self.assertEqual([x["kind"] for x in obs["declarations"]],["attribute","Alt"])
        self.assertFalse(review_packet(raw,{"declarations":[obs["declarations"][1]],"multiple_representation_keys":[]})["matches"])
        self.assertTrue(review_packet(raw,obs)["matches"])

    def test_refuse_unsupported_or_malformed(self):
        for raw in (b"<!DOCTYPE x><x/>",b"<broken",b"<none/>",b"<x>\0</x>"):
            with self.subTest(raw=raw),self.assertRaises(ValueError):inspect_packet(raw)
