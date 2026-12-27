import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from examples.pdf_marker_receipt import markers, probe

MARKER = "FICTIONAL-CASE-4927"


def fixtures(folder):
    import pymupdf
    base = folder / "source.pdf"
    rect = pymupdf.Rect(30, 60, 250, 90)
    with pymupdf.open() as doc:
        page = doc.new_page(width=300, height=160)
        page.insert_text((36, 80), MARKER, fontsize=12)
        page.insert_text((36, 125), "PUBLIC TEXT", fontsize=12)
        doc.set_metadata({"title": "Public sample", "subject": MARKER})
        doc.embfile_add("fictional.txt", MARKER.encode(), filename="fictional.txt")
        doc.save(base, garbage=4, deflate=False)
    for name in ("overlay", "page_only", "incremental", "rewrite"):
        dst = folder / (name + ".pdf")
        if name == "incremental":
            shutil.copyfile(base, dst)
        with pymupdf.open(dst if name == "incremental" else base) as doc:
            page = doc[0]
            if name == "overlay":
                page.draw_rect(rect, fill=(0, 0, 0), color=None, width=0, overlay=True)
            else:
                page.add_redact_annot(rect, fill=(0, 0, 0), cross_out=False)
                page.apply_redactions()
            if name in ("incremental", "rewrite"):
                doc.set_metadata({})
                doc.embfile_del("fictional.txt")
            if name == "incremental":
                doc.saveIncr()
            else:
                doc.save(dst, garbage=4, deflate=False)
    return {name: folder / (name + ".pdf") for name in ("source", "overlay", "page_only", "incremental", "rewrite")}


class PDFMarkerTests(unittest.TestCase):
    def test_actual_redaction_channels_and_incremental_history(self):
        try:
            import pymupdf
            import pypdf
        except ImportError:
            self.skipTest("native PDF dependencies")
        if not shutil.which("pdftoppm") or not shutil.which("pdftotext"):
            self.skipTest("Poppler command line tools unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp); paths = fixtures(folder)
            observed = {}; native_render = {}; poppler_render = {}
            before = {name: path.read_bytes() for name, path in paths.items()}
            for name, path in paths.items():
                observed[name] = probe(path, [MARKER])
                with pymupdf.open(path) as doc:
                    native_render[name] = hashlib.sha256(doc[0].get_pixmap().samples).hexdigest()
                    self.assertIn("PUBLIC TEXT", doc[0].get_text())
                pix = subprocess.run(["pdftoppm", "-r", "72", "-singlefile", str(path)], check=True, capture_output=True, timeout=20)
                poppler_render[name] = hashlib.sha256(pix.stdout).hexdigest()
                text = subprocess.run(["pdftotext", "-enc", "UTF-8", str(path), "-"], check=True, capture_output=True, timeout=20)
                self.assertEqual(MARKER.encode() in text.stdout, name in {"source", "overlay"})
            for hashes in [native_render, poppler_render]:
                self.assertEqual(hashes["page_only"], hashes["incremental"])
                self.assertEqual(hashes["incremental"], hashes["rewrite"])
                self.assertNotEqual(hashes["source"], hashes["rewrite"])
            for name in ("source", "overlay"):
                self.assertEqual(observed[name]["channels"]["mupdf_page_text"], 1)
                self.assertEqual(observed[name]["channels"]["pypdf_page_text"], 1)
            self.assertEqual(observed["page_only"]["channels"]["mupdf_page_text"], 0)
            self.assertEqual(observed["page_only"]["channels"]["mupdf_metadata"], 1)
            self.assertEqual(observed["page_only"]["channels"]["attachment_literal_bytes"], 1)
            self.assertTrue(before["incremental"].startswith(before["source"]))
            self.assertEqual(observed["incremental"]["channels"]["raw_literal"], 1)
            self.assertEqual(observed["incremental"]["channels"]["raw_contiguous_hex"], 1)
            self.assertEqual(observed["incremental"]["channels"]["mupdf_metadata"], 0)
            self.assertEqual(observed["incremental"]["channels"]["mupdf_page_text"], 0)
            self.assertEqual(observed["incremental"]["channels"]["attachment_literal_bytes"], 0)
            self.assertEqual(observed["rewrite"]["status"], "no_marker_detected_in_named_channels")
            self.assertEqual([x["status"] for x in observed.values()],
                             ["marker_detected"]*4+["no_marker_detected_in_named_channels"])
            contract = folder / "markers.json"; contract.write_text(json.dumps([MARKER]), encoding="utf8")
            for name, path in paths.items():
                result = subprocess.run([sys.executable, "-B", "-m", "examples.pdf_marker_receipt", str(path), str(contract)],
                                        capture_output=True, timeout=20)
                self.assertEqual(result.returncode, int(name != "rewrite"), result.stderr)
                self.assertNotIn(MARKER.encode(), result.stdout+result.stderr)
                self.assertEqual(json.loads(result.stdout), observed[name])
            invalid = folder / "invalid.pdf"; invalid.write_bytes(b"not a PDF")
            result = subprocess.run([sys.executable, "-B", "-m", "examples.pdf_marker_receipt", str(invalid), str(contract)],
                                    capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn(MARKER.encode(), result.stdout+result.stderr)
            self.assertEqual(before, {name: path.read_bytes() for name, path in paths.items()})
            print("PDF marker probes: five PDFs; three identical two-renderer outputs, continued disclosure in two; exact original bytes retained in incremental copy")

    def test_marker_contract_refuses_empty_duplicate_and_large_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"markers.json"
            for bad in ([], [MARKER, MARKER], ["a"], ["marker with whitespace"], ["x"*129], {"value": MARKER}):
                path.write_text(json.dumps(bad), encoding="utf8")
                with self.assertRaises(ValueError):
                    markers(path)
