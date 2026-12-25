import importlib.util
from pathlib import Path
import json
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from pdf_merge_receipt import compare, compare_with_labels, select_pages


class PDFSequenceTests(unittest.TestCase):
    def test_reference_selection_is_ordered_and_strict(self):
        self.assertEqual(select_pages(["a","b","c"], "3,1,3"), (["c","a","c"], [3,1,3]))
        for invalid in ("", "0", "-1", "01", "1:2", "1, 2", "4", "1,", "１", ",".join(["1"]*201)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                select_pages(["a","b","c"], invalid)

    def test_position_and_count_are_distinct(self):
        a,b,c=[((10,10),x) for x in ("a","b","c")]
        self.assertTrue(compare([a,b,c],[a,b,c])["matched"])
        self.assertEqual(compare([a,b,c],[b,a,c])["different_rendered_positions"],[1,2])
        self.assertEqual(compare([a,b,c],[a,a,c])["different_rendered_positions"],[2])
        result=compare([a,b,c],[a,c])
        self.assertEqual(result["different_rendered_positions"],[2])
        self.assertEqual(result["missing_tail_positions"],[3])
        self.assertEqual(compare([a],[a,b])["extra_tail_positions"],[2])
        self.assertFalse(compare([a],[((20,5),"a")])["matched"])


    def test_page_labels_are_separate_from_rendered_identity(self):
        a = ((10,10), "a", "A-1")
        b = ((10,10), "b", "B-1")
        unlabeled = [a[:2]+("",), b[:2]+("",)]
        result = compare_with_labels([a,b], unlabeled)
        self.assertEqual(result["different_rendered_positions"], [])
        self.assertEqual(result["different_page_label_positions"], [1,2])
        self.assertFalse(result["matched"])
        self.assertTrue(compare_with_labels([a,b], [a,b])["matched"])
        self.assertTrue(compare_with_labels(unlabeled, unlabeled)["matched"])
        self.assertEqual(compare_with_labels([a,b],[a])["missing_tail_positions"], [2])


@unittest.skipUnless(shutil.which("pdfunite") and all(importlib.util.find_spec(m) for m in
                     ("pypdfium2","PIL","reportlab")), "optional PDF tools unavailable")
class ActualMergeTests(unittest.TestCase):
    def test_pdfunite_outputs_with_equal_count_but_wrong_order_or_duplicate(self):
        from reportlab.pdfgen.canvas import Canvas
        from pdf_merge_receipt import read_pages
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            refs=[root/f"{i}.pdf" for i in range(1,4)]
            for i,path in enumerate(refs,1):
                canvas=Canvas(str(path),pagesize=(240,180),invariant=True)
                canvas.setFont("Helvetica",18)
                canvas.drawString(24,150,f"Fictional drawing {i}")
                canvas.rect(20+i*12,20,80,60)
                canvas.showPage();canvas.save()
            expected=read_pages(refs)
            for name,selection,changed,missing in (
                ("right",[0,1,2],[],[]),
                ("reordered",[1,0,2],[1,2],[]),
                ("duplicate",[0,0,2],[2],[]),
                ("short",[0,2],[2],[3]),
            ):
                result=root/f"{name}.pdf"
                subprocess.run(["pdfunite",*(str(refs[i]) for i in selection),str(result)],
                               check=True,capture_output=True)
                receipt=compare(expected,read_pages([result]))
                self.assertEqual(receipt["different_rendered_positions"],changed)
                self.assertEqual(receipt["missing_tail_positions"],missing)
                self.assertEqual(receipt["matched"],name=="right")
                if name=="duplicate":
                    proc=subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_merge_receipt.py")),
                                         str(result),*(str(p) for p in refs)],capture_output=True,text=True)
                    self.assertEqual(proc.returncode,1,proc.stderr)
                    self.assertEqual(json.loads(proc.stdout),receipt)

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "optional pypdf fixture dependency unavailable")
    def test_merge_visually_matches_but_declared_labels_are_lost(self):
        from reportlab.pdfgen.canvas import Canvas
        from pypdf import PdfReader, PdfWriter
        from pypdf.constants import PageLabelStyle
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = []
            for prefix in ("A-", "B-"):
                raw = root / (prefix + "raw.pdf")
                c = Canvas(str(raw), pagesize=(200,200), invariant=True)
                for i in range(1,3):
                    c.drawString(20,100,f"Fictional sheet {prefix}{i}")
                    c.showPage()
                c.save()
                w = PdfWriter(clone_from=raw)
                w.set_page_label(0,1,style=PageLabelStyle.DECIMAL,prefix=prefix,start=1)
                path = root / (prefix + "source.pdf")
                w.write(path)
                refs.append(path)
            expected = ["A-1","A-2","B-1","B-2"]
            candidate = root / "merged.pdf"
            subprocess.run(["pdfunite",*map(str,refs),str(candidate)], check=True, capture_output=True)
            self.assertEqual(PdfReader(candidate).page_labels, ["1","2","3","4"])
            w = PdfWriter(clone_from=candidate)
            w.set_page_label(0,1,style=PageLabelStyle.DECIMAL,prefix="A-",start=1)
            w.set_page_label(2,3,style=PageLabelStyle.DECIMAL,prefix="B-",start=1)
            preserved = root / "preserved.pdf"
            w.write(preserved)
            self.assertEqual(PdfReader(preserved).page_labels, expected)
            for path, option, code, changed in (
                (candidate, [], 0, None),
                (candidate, ["--require-page-labels"], 1, [1,2,3,4]),
                (preserved, ["--require-page-labels"], 0, []),
            ):
                proc = subprocess.run([sys.executable,str(Path(__file__).with_name("pdf_merge_receipt.py")),
                                       str(path),*map(str,refs),*option], capture_output=True,text=True)
                self.assertEqual(proc.returncode, code, proc.stderr)
                report = json.loads(proc.stdout)
                self.assertEqual(report["different_rendered_positions"], [])
                self.assertEqual(report.get("different_page_label_positions"), changed)



@unittest.skipUnless(all(importlib.util.find_spec(m) for m in
                     ("pypdfium2","PIL","reportlab","pypdf")), "optional PDF dependencies unavailable")
class ActualSubsetTests(unittest.TestCase):
    def test_explicit_subset_cli(self):
        from reportlab.pdfgen.canvas import Canvas
        from pypdf import PdfReader, PdfWriter
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.pdf"
            c = Canvas(str(source), pagesize=(144,144), invariant=True)
            for i in range(10):
                c.drawString(12,100,f"Fictional page {i+1}")
                c.showPage()
            c.save()
            raw = source.read_bytes()
            reader = PdfReader(source)
            for selection, status, changed in (([9,0,9],0,[]),([0,9,9],1,[1,2]),([9,0],1,[])):
                candidate = root / "candidate.pdf"
                writer = PdfWriter()
                writer.append(reader, pages=selection)
                writer.write(candidate)
                cmd = [sys.executable,str(Path(__file__).with_name("pdf_merge_receipt.py")),
                       str(candidate),str(source),"--reference-pages","10,1,10"]
                proc = subprocess.run(cmd,capture_output=True,text=True)
                self.assertEqual(proc.returncode,status,proc.stderr)
                report = json.loads(proc.stdout)
                self.assertEqual(report["reference_page_positions"],[10,1,10])
                self.assertEqual(report["different_rendered_positions"],changed)
                self.assertEqual(report["missing_tail_positions"],[3] if len(selection)==2 else [])
            self.assertEqual(subprocess.run(cmd[:-1]+["11"],capture_output=True).returncode,2)
            self.assertEqual(subprocess.run(cmd[:3]+[str(source),str(source)]+cmd[-2:],
                                            capture_output=True).returncode,2)
            self.assertEqual(source.read_bytes(),raw)


@unittest.skipUnless(all(importlib.util.find_spec(m) for m in
                     ("pypdfium2", "PIL", "reportlab")), "optional PDF dependencies unavailable")
class ActualSearchableTextTests(unittest.TestCase):
    def test_searchable_text_receipt(self):
        from reportlab.pdfgen.canvas import Canvas
        from pdf_merge_receipt import read_pages
        from unittest.mock import patch

        def write(path, words):
            c = Canvas(str(path), pagesize=(240, 160), invariant=True)
            for word in words:
                c.drawString(20, 120, "Record")
                if word is not None:
                    t = c.beginText(20, 80)
                    t.setTextRenderMode(3)
                    t.textLine(word)
                    c.drawText(t)
                c.showPage()
            c.save()

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.pdf"
            write(source, ["catalog 001", "catalog 002"])
            original = source.read_bytes()

            def cli(candidate, *options):
                before = candidate.read_bytes()
                proc = subprocess.run([sys.executable, str(Path(__file__).with_name("pdf_merge_receipt.py")),
                                       str(candidate), str(source), *options],
                                      capture_output=True, text=True)
                self.assertEqual(candidate.read_bytes(), before)
                return proc

            for name, words, changed in (
                ("correct", ["catalog 001", "catalog 002"], []),
                ("swapped", ["catalog 002", "catalog 001"], [1, 2]),
                ("absent", ["catalog 001", None], [2]),
            ):
                candidate = root / (name + ".pdf")
                write(candidate, words)
                default = cli(candidate)
                self.assertEqual(default.returncode, 0, default.stderr)
                self.assertNotIn("different_extracted_text_positions", json.loads(default.stdout))
                for flags in (["--require-extracted-text"],
                              ["--require-extracted-text", "--require-page-labels"]):
                    proc = cli(candidate, *flags)
                    self.assertEqual(proc.returncode, int(bool(changed)), proc.stderr)
                    report = json.loads(proc.stdout)
                    self.assertEqual(report["different_rendered_positions"], [])
                    self.assertEqual(report["different_extracted_text_positions"], changed)
                    self.assertNotIn("catalog", proc.stdout)
                    if "--require-page-labels" in flags:
                        self.assertEqual(report["different_page_label_positions"], [])
            chosen = root / "chosen.pdf"
            write(chosen, ["catalog 002", "catalog 001", "catalog 002"])
            proc = cli(chosen, "--require-extracted-text", "--reference-pages", "2,1,2")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout)["reference_page_positions"], [2, 1, 2])
            self.assertEqual(source.read_bytes(), original)
            with patch("pdf_merge_receipt.MAX_TEXT_CHARS", 1):
                self.assertEqual(len(read_pages([source])), 2)
                with self.assertRaisesRegex(ValueError, "text character budget"):
                    read_pages([source], include_text=True)
