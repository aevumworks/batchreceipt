import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from examples.xlsx_rich_emphasis_receipt import compare, observe, project
from examples.xlsx_merge_receipt import S


def rich(markup):
    return ET.fromstring(f'<si xmlns="{S}">{markup}</si>')


class EmphasisProjection(unittest.TestCase):
    def test_semantic_spans(self):
        a = rich('<r><rPr><b/></rPr><t>甲</t></r><r><rPr><b val="true"/></rPr><t>乙</t></r><r><t>丙</t></r>')
        b = rich('<r><rPr><b val="1"/></rPr><t>甲乙</t></r><r><rPr><i val="0"/></rPr><t>丙</t></r>')
        self.assertEqual(project(a), project(b))
        self.assertEqual(project(a), ("甲乙丙", ((0, 2, True, False),)))
        self.assertEqual(project(rich('<t>甲乙丙</t>')), ("甲乙丙", ()))
        for bad in ('<rPh><t>a</t></rPh>', '<t>_x0041_</t>',
                    '<r><rPr><b/><b/></rPr><t>a</t></r>'):
            with self.assertRaises(ValueError):
                project(rich(bad))


@unittest.skipUnless(all(importlib.util.find_spec(n) for n in ("openpyxl", "xlsxwriter")),
                     "requires native workbook libraries")
class NativeEmphasis(unittest.TestCase):
    def test_native_default_load_loses_emphasis(self):
        import openpyxl
        import xlsxwriter
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a, flattened, kept = (root/n for n in ("approved.xlsx", "flattened.xlsx", "kept.xlsx"))
            with xlsxwriter.Workbook(a) as book:
                sheet = book.add_worksheet("Report")
                bold, italic = book.add_format({"bold": True}), book.add_format({"italic": True})
                self.assertEqual(sheet.write_rich_string("A1", "Status: ", bold, "URGENT", " / ", italic, "review"), 0)
                self.assertEqual(sheet.write_string("A2", "literal control"), 0)
            for keep, path in ((False, flattened), (True, kept)):
                wb = openpyxl.load_workbook(a, rich_text=keep)
                wb["Report"]["B1"] = "unrelated edit"
                wb.save(path)
                wb.close()
            ref = a.read_bytes()
            pin = hashlib.sha256(ref).hexdigest()
            for path in (a, flattened, kept):
                wb = openpyxl.load_workbook(path, data_only=True)
                self.assertEqual(wb["Report"]["A1"].value, "Status: URGENT / review")
                self.assertEqual(wb["Report"]["A2"].value, "literal control")
                wb.close()
            self.assertTrue(compare(a, kept, "Report", ["A1", "A2"], pin)["matches"])
            result = compare(a, flattened, "Report", ["A1", "A2"], pin)
            self.assertFalse(result["matches"])
            self.assertEqual(result["changed"], [{"cell": "A1", "fields": ["explicit_emphasis_spans"]}])
            self.assertEqual(observe(a, "Report", ["A1"])["A1"][1],
                             ((8, 14, True, False), (17, 23, False, True)))
            args = [sys.executable, "-B", "-m", "examples.xlsx_rich_emphasis_receipt",
                    str(a), str(flattened), "--sheet", "Report", "--cell", "A1",
                    "--cell", "A2", "--require-approved-sha256", pin]
            cli = subprocess.run(args, capture_output=True, text=True)
            self.assertEqual(cli.returncode, 1)
            self.assertEqual(json.loads(cli.stdout), result)
            args[5] = str(kept)
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 0)
            args[-1] = "0"*64
            self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
            self.assertEqual(a.read_bytes(), ref)
            with self.assertRaises(ValueError):
                compare(a, kept, "Report", ["A1"], "0"*64)


if __name__ == "__main__":
    unittest.main()
