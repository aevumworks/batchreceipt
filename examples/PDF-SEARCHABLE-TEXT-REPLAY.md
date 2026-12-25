# A visually identical PDF may have different searchable text

A scanned PDF can have a text layer used for search and text extraction.
The existing [rendered-page receipt](PDF-MERGE-RECEIPT.md) intentionally
does not verify that layer.

## Actual controlled replay

Using ReportLab 4.4.10, pypdfium2 5.13.0, Pillow 13.0.0 and Poppler
pdftotext 25.03.0, we made two fictional pages with the same printed
text. Each carries a distinct synthetic catalog identifier in an
unpainted text layer (PDF text rendering mode 3). We did not run OCR
or use scanned customer files. Then we generated four controlled
deliveries and ran the existing PDFium rendered-page receipt plus
separate per-page direct text extraction in PDFium and Poppler.

| Candidate | Different rendered positions | Different PDFium text positions | Different Poppler text positions |
| --- | --- | --- | --- |
| Correct | none | none | none |
| Catalog text swapped | none | 1, 2 | 1, 2 |
| Second page catalog text absent | none | 2 | 2 |
| Printed text changed | 1, 2 | 1, 2 | 1, 2 |

Both extraction engines agree about which pages changed, while exact
strings are only compared within each engine, not across engines.
Two actual runs gave byte-identical result lines. The result explains
a limit of raster-only acceptance: both visible delivery and an
independently approved searchable-text reference may matter.

These are deliberately constructed inputs, not a claim of an OCR or
PDF library bug. Text extraction equality does not establish semantic
accuracy, reading order, accessibility, OCR quality or semantic
equivalence across different extractors. It may reject intended
reformatting; use it only where the approved extraction contract
requires equality. No input is shared, modified or printed by the
replay; report positions are one-based.

## Reproduce

With the optional dependencies above and `pdftotext` on PATH, place
the script beside `pdf_merge_receipt.py` in `examples/` and run
`python searchable_pdf_replay.py`. Only invented temporary PDF files
are created.

```python
"""Synthetic searchable-PDF delivery replay, no private files or OCR service."""
import json
from pathlib import Path
import subprocess
import tempfile

import pypdfium2 as pdfium
from reportlab.pdfgen import canvas
from pdf_merge_receipt import compare, read_pages


def write_pdf(path, words, visible="Record"):
    c = canvas.Canvas(str(path), pagesize=(240, 160), invariant=1)
    for word in words:
        c.drawString(20, 120, visible)
        if word is not None:
            t = c.beginText(20, 80)
            t.setTextRenderMode(3)
            t.textLine(word)
            c.drawText(t)
        c.showPage()
    c.save()


def pdfium_text(path):
    result = []
    with pdfium.PdfDocument(path) as doc:
        for page in doc:
            tp = page.get_textpage()
            try:
                result.append(tp.get_text_range())
            finally:
                tp.close()
                page.close()
    return result


def poppler_text(path, count):
    return [subprocess.check_output([
        "pdftotext", "-f", str(i), "-l", str(i), "-enc", "UTF-8",
        str(path), "-"], text=True, encoding="utf-8") for i in range(1, count + 1)]


def changed_positions(expected, actual):
    assert len(expected) == len(actual)
    return [i for i, (a, b) in enumerate(zip(expected, actual), 1) if a != b]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        reference = d / "reference.pdf"
        write_pdf(reference, ["catalog 001", "catalog 002"])
        raster = read_pages([reference])
        text_a = pdfium_text(reference)
        text_b = poppler_text(reference, 2)
        cases = [
            ("correct", ["catalog 001", "catalog 002"], "Record", [], []),
            ("search_text_swapped", ["catalog 002", "catalog 001"], "Record", [], [1, 2]),
            ("search_text_absent", ["catalog 001", None], "Record", [], [2]),
            ("visible_changed", ["catalog 001", "catalog 002"], "Changed", [1, 2], [1, 2]),
        ]
        for name, words, visible, raster_wanted, text_wanted in cases:
            path = d / (name + ".pdf")
            write_pdf(path, words, visible)
            raster_changed = compare(raster, read_pages([path]))["different_rendered_positions"]
            a = changed_positions(text_a, pdfium_text(path))
            b = changed_positions(text_b, poppler_text(path, 2))
            assert raster_changed == raster_wanted and a == b == text_wanted, (name, raster_changed, a, b)
            print(json.dumps({"case": name, "different_raster_positions": raster_changed,
                              "different_pdfium_text_positions": a,
                              "different_poppler_text_positions": b}))


if __name__ == "__main__":
    main()
```
