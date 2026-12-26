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

## Public document check

We also downloaded the official five-page [W3C PDF17 teaching example](https://www.w3.org/WAI/WCAG21/working-examples/pdf-page-numbers/page-numbers.pdf). Its SHA-256 was `a680a8e52b4a9a3df0ed9b45eefb0d116d8b9384d468b662e71a902e7a29f51a`, unchanged at the end of the experiment. Using the actual new `--require-extracted-text` option, PDFium 5.13.0, pypdf 6.21.4 and Poppler 25.03.0:

| Delivery | Raster positions changed | Text positions changed | Label positions changed | Result |
|---|---|---|---|---|
| Explicit repeated subset 5,1,5 (pypdf) | none | none | not requested | pass |
| Two copies merged (pdfunite), 10 pages | none | none | not requested | pass |
| Same 10-page merge with labels also required | none | none | 1–10 | fail |
| Controlled synthetic search-text addition on page 2 | none | 2 | not requested | fail |

The fourth candidate is deliberately modified, not an error in the W3C document. The default raster-only command passed it. This public input confirms that the text and navigation-label checks are independent; simply enabling one does not validate the other. No modified copy or extracted text is distributed, and this is not an accessibility certification.

## A public tagged OCR example requires recipient-specific text evidence

The PDF Association's [G2_06 technique](https://pdfa.org/techniques-for-accessible-pdf/actualtext-provides-correct-extractable-characters-in-place-of-ocr-errors/UA1_Tpdf-G2_06/)
illustrates corrective ActualText on a Span in a tagged scanned PDF.
The association identifies this as a PASS example of its specific
technique, with effective use dependent on tagged PDF support, not a
promise about every extraction program.

Download the [original PDF in the Association's pinned public repository](https://github.com/pdf-association/techniques-for-accessible-pdf/blob/3e31095d8aeea941eccbbb766a23369374c2e9a6/fundamentals/2-text/G2_06-ActualText-provides-correct-extractable-characters-in-place-of-OCR-errors/UA1_Tpdf-G2_06.pdf).
Our replay uses that official Git version (45,373 bytes, SHA-256
`d7de1e10e633b7e6b5e93d7c45c9153e225eee5ae1e961186b93ae21d00025f0`),
not a redistributed copy. The website download itself was not accessible
from the test terminal; the website sample was rendered by the web research tool and inspected
separately, and byte identity between these two distribution routes was
not established.

```sh
python -m examples.pdf_actualtext_reader_replay UA1_Tpdf-G2_06.pdf
```

With PyMuPDF 1.26.6, pypdfium2 5.13.0, pypdf 6.21.4 and Poppler 25.03.0,
we checked one independent expected phrase against the extracted text,
and separately checked for the erroneous invisible OCR prefix.
Direct pypdf traversal of the pinned structure found one ActualText
Span containing the expected corrected wording.

| Native reader and mode | Nonempty text | Correct phrase present | Raw erroneous OCR prefix present |
| --- | --- | --- | --- |
| PyMuPDF default | yes | yes | no |
| PyMuPDF explicit ignore-ActualText flag | yes | yes | yes |
| PDFium get_text_range | yes | no | yes |
| pypdf extract_text | yes | no | yes |
| Poppler pdftotext | yes | no | yes |
| Poppler pdfinfo -struct-text | yes | no | yes |

Even the explicit ignore-ActualText control returns both strings in
this PyMuPDF version. A selected-text contract must say whether the
corrected text alone is required, rather than merely checking for a
nonempty extraction or its inclusion as a substring. The existing
**same-document** PDFium render/text pair receipt and Poppler tag
comparison each return success on this exact PDF, as intended: equality
to a reference is not an independent assertion about text correctness.
This is not a defect claim against the example or a universal
reader/accessibility/assistive-technology assessment. No real end-user
experience or PDF/UA conformance is measured. Reader versions, flags and
the independently chosen expected phrase form part of the observed
handoff. The replay is opt-in, pins the input bytes, prints booleans and
tool versions rather than page contents, and never edits the PDF.

[Frozen named-reader observations](pdf-actualtext-reader-observed.json).

## Check an explicit recipient text contract

Use the source-only `pdf_text_contract` command for a trusted local PDF and
one independently approved reader-and-page contract, instead of relying
only on equality to a previous document. An invented contract:

```json
{
  "version": 1,
  "backend": "pymupdf",
  "reader_version": "PyMuPDF 1.26.6",
  "pages": [
    {"page": 1, "required": ["approved phrase"], "forbidden": ["obsolete phrase"]}
  ]
}
```

```sh
python -m pip install pymupdf==1.26.6
python -m examples.pdf_text_contract delivery.pdf text-contract.json
```

The explicit backend can be `pymupdf`, `pdfium`, `pypdf`, or
`poppler` (the latter requires local pdftotext and pdfinfo).
An optional exact `reader_version` pin is checked before extraction;
without it the observed version is still recorded. Each selected physical
page requires at least one literal substring and may forbid others.
Checks are case-sensitive, do not normalize whitespace or reconstruct
text across page boundaries, and do not test word boundaries, reading
order, text visibility, accessibility conformance or all page content.
Exit 0 means all selected phrases match as declared, 1 means missing or
forbidden substrings, 2 means review unavailable. Output contains page
and one-based phrase indices, byte SHA-256 of the input PDF and contract,
and the selected reader/version, not raw document text or phrase values.

The same input bytes are read once (PDF up to 64 MiB, contract up to
256 KiB) and supplied to the selected reader. Up to 32 distinct physical
pages, 32 required/forbidden items each, 256 characters per phrase, and
a two-million-character collected text budget. Use trusted local files;
these are review bounds, not a PDF parser resource or security sandbox.

The existing public G2_06 example was separately run through this
general contract using its known corrected sentence as required and
the observed erroneous OCR prefix as forbidden: default PyMuPDF
passed, and PDFium, pypdf and Poppler failed both literal checks on page
1. The exact PDF hash matched the linked official repository artifact.
This confirms the selected reader's output, not whether the PDF is
accessible or whether different software will behave the same way.
Four additional synthetic native-reader controls are tested in CI
without fetching the external example.
