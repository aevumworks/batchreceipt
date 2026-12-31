import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from xml.etree.ElementTree import ParseError

from examples.epub_anchor_nesting import document, inspect_epub


def html(body):
    return ('<!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml"><body>'
            + body + '</body></html>').encode()


class EpubAnchorTests(unittest.TestCase):
    def test_nesting_not_count(self):
        good = document(html('<a href="https://example.com">Text</a><a href="#n">1</a>'))
        bad = document(html('<a href="https://example.com">Text<span><a href="#n">1</a></span></a>'))
        self.assertEqual(good, {"anchors": 2, "nested_anchors": 0})
        self.assertEqual(bad, {"anchors": 2, "nested_anchors": 1})

    def test_multiple_documents_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "book.epub"
            for nested in (False, True):
                with ZipFile(p, "w") as z:
                    z.writestr("chapter1.xhtml", html('<a href="#a">First</a>'))
                    z.writestr("chapter2.xhtml", html('<a href="#a"><a href="#b">2</a></a>' if nested
                                                      else '<a href="#a">2</a><a href="#b">3</a>'))
                before = p.read_bytes()
                r = subprocess.run([sys.executable, "-S", "-B", "-m", "examples.epub_anchor_nesting",
                                    str(p)], capture_output=True)
                self.assertEqual(r.returncode, int(nested))
                self.assertEqual(json.loads(r.stdout), inspect_epub(p))
                self.assertEqual(before, p.read_bytes())

    def test_unavailable(self):
        for b in (b'<html/>', b'<html', b'<!DOCTYPE html SYSTEM "unused"><html/>'):
            with self.subTest(b=b), self.assertRaises((ValueError, ParseError)):
                document(b)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "book.epub"
            with ZipFile(p, "w") as z:
                z.writestr("chapter.html", html(""))
            with self.assertRaises(ValueError):
                inspect_epub(p)

    def test_captures(self):
        root = Path(__file__).parent
        for v in ("3111", "315"):
            cases = json.loads((root / f"epub-anchors-{v}.json").read_text())["cases"]
            self.assertEqual(len(cases), 24)
            for c in cases:
                self.assertEqual(c["nested_anchors"], c["notes"] if c["nested_source"] else 0)
                self.assertEqual(c["matched"], not c["nested_source"])
