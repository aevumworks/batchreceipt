"""Native declaration-only experiment; not a conditional-format renderer."""
import importlib.util
from pathlib import Path
import re
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in
                         ("openpyxl", "pandas", "xlsxwriter")),
                     "optional native spreadsheet dependencies")
class ConditionalRuleReplay(unittest.TestCase):
    def test_native_same_values_stop_and_priority(self):
        import openpyxl
        import pandas as pd
        import xlsxwriter

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            approved = root / "approved.xlsx"
            with xlsxwriter.Workbook(approved) as book:
                sheet = book.add_worksheet("Report")
                amber = book.add_format({"bg_color": "#FFB000"})
                red = book.add_format({"font_color": "#C00000"})
                sheet.write_row("A1", ["label", "value", "static control"])
                for row, value in enumerate((-1, 6, 10), 1):
                    sheet.write_row(row, 0, [f"row{row}", value])
                sheet.write("C2", "amber", amber)
                sheet.write("C3", "red", red)
                for threshold, fmt in ((5, amber), (7, red)):
                    sheet.conditional_format("B2:B4", {
                        "type": "cell", "criteria": ">", "value": threshold,
                        "format": fmt})

            with ZipFile(approved) as archive:
                parts = {name: archive.read(name) for name in archive.namelist()}
            path = "xl/worksheets/sheet1.xml"
            raw = parts[path]
            pattern = rb"<conditionalFormatting .*?</conditionalFormatting>"
            blocks = re.findall(pattern, raw)
            self.assertEqual(len(blocks), 1)
            block = blocks[0]
            rules = re.findall(rb"<cfRule .*?</cfRule>", block)
            self.assertEqual(len(rules), 2)
            first, second = rules
            self.assertIn(b'priority="1"', first)
            self.assertIn(b'priority="2"', second)
            self.assertNotIn(b"stopIfTrue", block)
            stop = first.replace(b'priority="1"', b'priority="1" stopIfTrue="1"')
            swapped_first = stop.replace(b'priority="1"', b'priority="2"')
            swapped_second = second.replace(b'priority="2"', b'priority="1"')
            fill = ("greaterThan", ("5",), False, False, True)
            font = ("greaterThan", ("7",), False, True, False)
            stopped_fill = ("greaterThan", ("5",), True, False, True)
            arms = (
                ("baseline", block, (fill, font)),
                ("stop", block.replace(first, stop), (stopped_fill, font)),
                ("physical-order", block.replace(first + second, second + first), (fill, font)),
                ("swap-priority", block.replace(first + second, swapped_first + swapped_second),
                 (font, stopped_fill)),
            )
            frame = pd.read_excel(approved)
            for name, replacement, expected in arms:
                with self.subTest(arm=name):
                    candidate = root / f"{name}.xlsx"
                    if name != "baseline":
                        self.assertNotEqual(replacement, block)
                    altered = raw.replace(block, replacement)
                    with ZipFile(candidate, "w", ZIP_DEFLATED) as archive:
                        for n, data in parts.items():
                            archive.writestr(n, altered if n == path else data)
                    with ZipFile(candidate) as archive:
                        self.assertEqual(set(archive.namelist()), set(parts))
                        self.assertEqual(re.sub(pattern, b"", archive.read(path)),
                                         re.sub(pattern, b"", raw))
                        for n, data in parts.items():
                            if n != path:
                                self.assertEqual(archive.read(n), data, n)
                    pd.testing.assert_frame_equal(frame, pd.read_excel(candidate))
                    book = openpyxl.load_workbook(candidate)
                    try:
                        sheet = book["Report"]
                        self.assertEqual([sheet[f"B{i}"].value for i in range(2, 5)], [-1, 6, 10])
                        ranges = list(sheet.conditional_formatting)
                        self.assertEqual([str(r.sqref) for r in ranges], ["B2:B4"])
                        ordered = sorted(sheet.conditional_formatting[ranges[0]],
                                         key=lambda rule: rule.priority)
                        self.assertEqual([rule.priority for rule in ordered], [1, 2])
                        self.assertEqual(
                            tuple((r.operator, tuple(r.formula), bool(r.stopIfTrue),
                                   r.dxf.font is not None, r.dxf.fill is not None)
                                  for r in ordered), expected)
                    finally:
                        book.close()
