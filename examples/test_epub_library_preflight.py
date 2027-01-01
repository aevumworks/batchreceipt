import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from examples.epub_library_preflight import inspect_books
from examples.epub_spine_fallback_native import make

class LibraryTest(unittest.TestCase):
    def test_two_native_mixed_library_captures(self):
        here=Path(__file__).resolve().parent
        for name in ("epub-library-3111.json","epub-library-315.json"):
            x=json.loads((here/name).read_text(encoding="utf-8"))
            self.assertEqual(x["counts"],{"pass":2,"review":4,"unavailable":1})
            self.assertEqual([(r["file"],r["status"],r["findings"]) for r in x["books"]],
                [("clean.epub","pass",[]),("nested.epub","review",["nested_anchors"]),
                 ("direct.epub","pass",[]),("missing.epub","unavailable",["file_unavailable"]),
                 ("bitmap.epub","review",["fallback_required"]),("chain.epub","review",["fallback_required"]),
                 ("unavailable.epub","review",["unresolved_xhtml_spine"])])
    def test_all_three_exit_codes_and_later_file_after_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);a=d/"clean.epub";b=d/"review.epub";c=d/"missing.epub"
            make(a,"direct","middle");make(b,"chain","middle")
            before={p:p.read_bytes() for p in (a,b)}
            for paths,status in (([a],0),([a,b],1),([a,c,b],2)):
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.epub_library_preflight",*map(str,paths)],
                                 capture_output=True,text=True,timeout=20)
                self.assertEqual(r.returncode,status,r.stderr)
                report=json.loads(r.stdout)
                self.assertEqual(report,inspect_books(paths))
                self.assertEqual([row["file"] for row in report["books"]],list(map(str,paths)))
                for p,row in zip(paths,report["books"]):
                    if p in before:self.assertEqual(row["sha256"],hashlib.sha256(before[p]).hexdigest())
                    else:self.assertIsNone(row["sha256"])
            for p,raw in before.items():self.assertEqual(p.read_bytes(),raw)
            self.assertFalse(c.exists())
    def test_invalid_local_file_does_not_hide_later_valid_book(self):
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory);a=d/"not-epub.epub";b=d/"ok.epub"
            a.write_bytes(b"invented plain local text");make(b,"direct","middle")
            report=inspect_books([a,b])
            self.assertEqual(report["counts"],{"pass":1,"review":0,"unavailable":1})
            self.assertEqual(report["books"][0]["findings"],["spine_unavailable","anchors_unavailable"])
            self.assertEqual(report["books"][0]["sha256"],hashlib.sha256(a.read_bytes()).hexdigest())
            self.assertEqual(report["books"][1]["status"],"pass")
