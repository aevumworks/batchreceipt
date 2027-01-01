import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from examples.epub_spine_fallback import inspect
from examples.epub_spine_fallback_native import make

class FallbackTest(unittest.TestCase):
    def test_native_captures_and_independent_spine_roster(self):
        here=Path(__file__).resolve().parent
        first=json.loads((here/"epub-fallback-3111.json").read_text(encoding="utf-8"))
        second=json.loads((here/"epub-fallback-315.json").read_text(encoding="utf-8"))
        self.assertEqual(first,second)
        self.assertEqual(len(first),10)
        self.assertEqual(sum(r["matches_profile"] for r in first),2)
        with tempfile.TemporaryDirectory() as directory:
            for r in first:
                p=Path(directory)/"sample.epub";make(p,r["kind"],r["order"])
                self.assertEqual(inspect(p),r["plan"])
                targets={"direct":["extra"],"bitmap":["foreign","extra"],"chain":["chain","foreign","extra"],
                         "text":["text","extra"],"unavailable":["unavailable"]}[r["kind"]]
                i=1 if r["order"]=="middle" else 0
                self.assertEqual(r["plan"]["spine"][i]["chain"],targets)
                self.assertEqual(r["plan"]["spine"][i]["selected"],None if r["kind"]=="unavailable" else "OPS/extra.xhtml")
                self.assertEqual(r["exit"],0)
    def test_read_only_cli_and_unavailable(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"sample.epub"
            for kind,code in (("chain",0),("unavailable",1)):
                make(p,kind,"middle");before=p.read_bytes()
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.epub_spine_fallback",str(p)],
                                 capture_output=True,text=True,timeout=20)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(json.loads(r.stdout),inspect(p))
                self.assertEqual(p.read_bytes(),before)
            r=subprocess.run([sys.executable,"-S","-B","-m","examples.epub_spine_fallback",str(p)+"-absent"],
                             capture_output=True,text=True,timeout=20)
            self.assertEqual(r.returncode,2)
    def test_repeated_occurrences_and_non_linear(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)/"sample.epub";q=Path(directory)/"second.epub";make(p,"bitmap","middle")
            with ZipFile(p) as src,ZipFile(q,"w") as dst:
                for info in src.infolist():
                    raw=src.read(info)
                    if info.filename=="OPS/book.opf":
                        raw=raw.replace(b'<itemref idref="foreign"/>',b'<itemref idref="foreign" linear="no"/><itemref idref="extra"/>')
                    dst.writestr(info,raw)
            r=inspect(q)
            self.assertEqual([row["selected"] for row in r["spine"]],["OPS/first.xhtml","OPS/extra.xhtml","OPS/extra.xhtml","OPS/last.xhtml"])
            self.assertEqual([row["linear"] for row in r["spine"]],["yes","no","yes","yes"])
