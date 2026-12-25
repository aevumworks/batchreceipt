# Tagged reading order can differ while three other PDF receipts agree

The [searchable text replay](PDF-SEARCHABLE-TEXT-REPLAY.md) and existing
PDF merge receipt distinguish rendered pages, PDFium-extracted text
and navigation labels. The structural tag sequence is another
contract: [W3C PDF3](https://www.w3.org/WAI/WCAG22/Techniques/pdf/PDF3)
discusses correct reading order, and the PDF Association provides
[correct](https://pdfa.org/techniques-for-accessible-pdf/content-in-columns-correctly-ordered/UA1_Tpdf-G4_03/)
and [incorrect](https://pdfa.org/techniques-for-accessible-pdf/content-in-columns-incorrectly-ordered/UA1_Tpdf-G4_F03/)
two-column examples. These motivate the experiment; the two provider
PDF downloads returned HTTP 403 in this shell, so no local-render
results for those documents are claimed.

## Original controlled pair

We generated a single-page marked two-column PDF with four invented
text markers, a Document structure element, four paragraph children
and a parent tree. The twin changes only the sibling sequence within
the document element's child array. No external PDF is modified.

Expected column-first tag sequence: LEFT-01, LEFT-02, RIGHT-01, RIGHT-02.
Controlled interleaving: LEFT-01, RIGHT-01, LEFT-02, RIGHT-02.

Two actual runs using pypdf 6.21.4, ReportLab 4.4.10, PDFium 5.13.0,
Pillow 13.0.0, pdftotext 25.03.0 and pdfinfo 26.05.0 agreed:

| Contract | Observed before vs. after |
| --- | --- |
| Decoded page content stream bytes | equal |
| Rendered PDFium RGB samples | equal |
| PDFium page navigation label | equal |
| PDFium ordinary extracted text | equal |
| Poppler pdftotext ordinary extraction | equal |
| Poppler pdfinfo -struct-text marker order | differs, positions 2 and 3 |

The actual BatchReceipt command combining both optional
`--require-page-labels` and `--require-extracted-text` exited 0 on
these original files. Hence the existing receipt is behaving as
documented but is not a tag-reading-order checker.

The output verifies this small controlled tag sequence, not PDF/UA
or WCAG compliance, actual screen-reader behavior, or every kind of
structure element. A valid structure tree, correct roles, alternate
text, language, reading content and human accessibility testing are
separate requirements. The pypdf private fixture-building methods
below are used strictly for this version-pinned, original synthetic
test; they are not a recommendation to modify arbitrary documents.

## Reproduce

Save the script as `pdf_tag_order_replay.py` in an isolated directory
with the optional Python dependencies and Poppler commands on PATH.
The generated files are temporary and the output contains no external
document text.

```python
"""Measure a controlled structure-child-order change on original marked PDF pages."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import tempfile
from reportlab.pdfgen.canvas import Canvas
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (ArrayObject, BooleanObject, DictionaryObject,
                           NameObject, NumberObject, TextStringObject)
import pypdfium2 as pdfium

N = NameObject
MARKERS = ["LEFT-01","LEFT-02","RIGHT-01","RIGHT-02"]


def tagged_pair(directory):
    raw = directory / "raw.pdf"
    c = Canvas(str(raw), pagesize=(320, 200), invariant=True)
    for i, (word, x, y) in enumerate(zip(MARKERS,[25,25,180,180],[150,120,150,120])):
        c.addLiteral(f"/P <</MCID {i}>> BDC")
        c.drawString(x, y, word)
        c.addLiteral("EMC")
    c.showPage()
    c.save()
    w = PdfWriter(clone_from=raw)
    page = w.pages[0]
    page[N("/StructParents")] = NumberObject(0)
    root = DictionaryObject({N("/Type"):N("/StructTreeRoot")})
    root_ref = w._add_object(root)
    document = DictionaryObject({N("/Type"):N("/StructElem"),N("/S"):N("/Document"),N("/P"):root_ref})
    doc_ref = w._add_object(document)
    children = []
    for i in range(4):
        element = DictionaryObject({N("/Type"):N("/StructElem"),N("/S"):N("/P"),
            N("/P"):doc_ref,N("/Pg"):page.indirect_reference,N("/K"):NumberObject(i)})
        children.append(w._add_object(element))
    document[N("/K")] = ArrayObject(children)
    root[N("/K")] = doc_ref
    root[N("/ParentTree")] = w._add_object(DictionaryObject({N("/Nums"):ArrayObject([
        NumberObject(0),ArrayObject(children)])}))
    root[N("/ParentTreeNextKey")] = NumberObject(1)
    w.root_object[N("/StructTreeRoot")] = root_ref
    w.root_object[N("/MarkInfo")] = DictionaryObject({N("/Marked"):BooleanObject(True)})
    w.root_object[N("/Lang")] = TextStringObject("en")
    before = directory / "before.pdf"
    after = directory / "after.pdf"
    w.write(before)
    # Same children and parent-tree lookup, different sibling order only.
    document[N("/K")] = ArrayObject([children[i] for i in (0,2,1,3)])
    w.write(after)
    return before, after


def observe(path):
    with pdfium.PdfDocument(path) as doc:
        page = doc[0]
        bitmap = page.render(scale=1)
        tp = page.get_textpage()
        try:
            result = (hashlib.sha256(bitmap.to_pil().convert("RGB").tobytes()).hexdigest(),
                      doc.get_page_label(0),tp.get_text_range())
        finally:
            tp.close()
            bitmap.close()
            page.close()
    ordinary = subprocess.check_output(["pdftotext", "-enc", "UTF-8",str(path),"-"],text=True)
    structure = subprocess.check_output(["pdfinfo","-struct-text",str(path)],text=True)
    tags = re.findall(r"\b(?:LEFT|RIGHT)-0[12]\b",structure)
    stream = PdfReader(path).pages[0].get_contents().get_data()
    return (*result,ordinary,tags,hashlib.sha256(stream).hexdigest())


def main():
    with tempfile.TemporaryDirectory() as temp:
        a,b=tagged_pair(Path(temp))
        x,y=observe(a),observe(b)
        assert x[:4]==y[:4], "ordinary views differ"
        assert x[5]==y[5], "page stream changed"
        assert x[4]==MARKERS and y[4]==[MARKERS[i] for i in (0,2,1,3)], (x[4],y[4])
        print(json.dumps({"same_raster":x[0]==y[0],"same_label":x[1]==y[1],
                          "same_pdfium_text":x[2]==y[2],"same_poppler_text":x[3]==y[3],
                          "same_page_stream":x[5]==y[5],"tag_order_before":x[4],"tag_order_after":y[4]}))


if __name__ == "__main__":
    main()
```

## Optional document-level structural-text receipt

    python examples/pdf_tag_text_receipt.py approved.pdf delivered.pdf

This optional, read-only command compares the exact UTF-8 structure
and text reported by the same installed `pdfinfo -struct-text`.
Use it only when the caller has independently approved the reference's
tag sequence. Both sources must be marked tagged by `pdfinfo`, with
nonempty textual structure output. An untagged PDF, an empty
structural-text response, a reported diagnostic or an unsupported
Poppler version is unverified, not a match. The command compares
whole-document output, not individual pages, and reports only the
boolean result, not extracted content or paths.

Exit 0 means the reported structure/text matches; 1 means it differs;
2 means unverified. Equal output does not imply that all marks are
resolved, that a structure tree is valid, or that a screen reader
will produce the intended reading order. There is no PDF/UA or WCAG
certification. Encoding and formatting variations can cause differences;
use the same Poppler version on both inputs. Local trusted PDF files
only; the input limit is 64 MiB per file, subprocess timeout 20 seconds
per inspection, accepted output limit 1 MiB (not a process-memory
limit).

The local real integration test used pdfinfo 26.05.0: identical tagged
input passed, the exact tag-only twin failed, and untagged inputs were
unverified. All input bytes remained unchanged. The previous seven
PDF receipt tests also passed. Run:

    python -m unittest discover -s examples -p test_pdf_tag_text_receipt.py -v

The standalone command requires Poppler; the optional fixture test also
requires ReportLab and pypdf/PDFium/Pillow. This was tested locally and
is not a claim of hosted CI coverage.
