# Verify the ordered rendered pages of a PDF merge

A three-page PDF may contain the right number of pages but the wrong
page sequence, or a duplicated drawing in place of another one.
The optional receipt accepts the independently approved input PDFs in
their intended order and compares each rendered page with the final
candidate. It is complementary to a file byte receipt, not a fuzzy or
semantic drawing matcher.

```sh
python -m pip install pypdfium2==5.13.0 Pillow==13.0.0
python examples/pdf_merge_receipt.py merged.pdf first.pdf second.pdf third.pdf
```

At one fixed PDFium render setting (scale 1, approximately 72 DPI on
ordinary PDF pages), compare RGB sample bytes and exact raster dimensions
for every page in sequence. The report contains page positions and
counts, not text, hashes, or rendered images. It refuses empty input,
more than 200 pages per side, or individual page geometries above the
10-million-pixel budget. All source and candidate PDFs stay unchanged.

- Exit 0: the rendered sequences agree.
- Exit 1: the count or at least one corresponding rendered position differs.
- Exit 2: the check could not be completed.

Missing/extra tail positions describe the length difference, not the
precise identity of a page added or lost inside the sequence. The check
does not try to align different edits. Completely indistinguishable
rendered pages cannot be distinguished; small differences below the
render setting's sampling can be missed. Different encoding, rendering
dependencies or intended editing may trigger a mismatch. It does not
validate PDF structure, hidden text (unless explicitly requested), metadata, signatures, engineering
dimensions, page labels (unless explicitly requested), or semantic accuracy. Treat it as narrow local
visual-delivery evidence using one renderer, not a legal certification.

## Actual pdfunite replay

On Poppler pdfunite 25.03.0, pypdfium2 5.13.0, Pillow 13.0.0 and ReportLab 4.4.10, three
fictional drawings were merged with the real CLI. All commands completed.
The intentionally wrong merges are controlled examples, not bugs in
pdfunite; the tool faithfully executed the requested order.

| Merge | Page count | Different rendered positions | Missing tail positions |
| --- | ---: | --- | --- |
| 1, 2, 3 | 3 | none | none |
| 2, 1, 3 | 3 | 1, 2 | none |
| 1, 1, 3 | 3 | 2 | none |
| 1, 3 | 2 | 2 | 3 |

Run the actual integration and the pure sequence tests with:

```sh
python -m unittest discover -s examples -p test_pdf_merge_receipt.py -v
```

Optional PDF dependencies and pdfunite are necessary for the integration
test; otherwise that test is skipped. No private customer file was used.

For a CI job where this integration must run, the optional
[required-test receipt](REQUIRED-TEST-RECEIPT.md) rejects a successful
suite if the specifically declared integration test was skipped or missing.

## Optional: preserve document navigation labels

PDF page labels are navigation aliases, not page numbers printed in the
drawing. A visually identical merge can lose them. For a delivery where
the approved input labels must remain attached to each ordered page:

```sh
python examples/pdf_merge_receipt.py merged.pdf first.pdf second.pdf --require-page-labels
```

This compares the exact strings returned by PDFium at every shared position
and adds `different_page_label_positions` to the receipt. Blank returned
labels compare as blank, not inferred ordinal page numbers. Repeated
labels are allowed. This does not certify uniqueness, printed numbers,
bookmarks, or every viewer's display behavior. The default check is unchanged.

A local controlled replay using Poppler pdfunite 25.03.0 and pypdf 6.21.4
merged two synthetic two-page documents with labels A-1, A-2, B-1, B-2.
Both tools produced four visually identical ordered pages but omitted
the labels. PDFium reported four empty labels; pypdf's effective labels
were 1 through 4. The opt-in receipt rejected all four missing label
positions; an independently labeled control passed. This illustrates an
optional delivery contract, not a general defect in PDF merge tools.
The integration fixture additionally needs pypdf.

### Independent W3C PDF17 teaching document

[W3C's PDF17 technique](https://www.w3.org/WAI/WCAG21/Techniques/pdf/PDF17)
provides a five-page [working PDF](https://www.w3.org/WAI/WCAG21/working-examples/pdf-page-numbers/page-numbers.pdf)
with Roman front matter and Arabic main-page numbering. The local
download has SHA-256
`a680a8e52b4a9a3df0ed9b45eefb0d116d8b9384d468b662e71a902e7a29f51a`.
PDFium independently reads labels i, ii, iii, iv, 1. We appended one
fictional labeled page (A-1), using actual Poppler pdfunite 25.03.0.
All six rendered page positions matched but **all six navigation
labels were lost**. The opt-in receipt rejected positions 1–6;
an explicitly relabeled control preserved both comparisons.

```sh
python examples/pdf17_label_replay.py page-numbers.pdf --out local-pdf17-replay
```

The replay needs the public source PDF, PDFium/Pillow, pdfunite, pypdf
and ReportLab, and writes only a new local directory. The observed
run used pypdf 6.21.4, pypdfium2 5.13.0, Pillow 13.0.0. No source
document or modified PDF is bundled. This verifies only raster
sequence and the navigation-label contract; neither the merge nor
the relabeled control is certified for accessibility, tags, reading
order or WCAG compliance. The input sample is a teaching example,
not a customer document.

## Page-range composition can silently change the chosen pages

[pypdf #4695](https://github.com/py-pdf/pypdf/issues/4695) reports
a problem adding page ranges containing end-relative indices.
We independently generated ten distinguishable pages and tested the
published pypdf 6.21.4 and 7.4.2 packages with real PDF writer output
and the existing PDFium receipt. Both versions gave the same results:

| Two zero-based range expressions | Explicit ascending union | Addition result | Raster receipt |
| --- | --- | --- | --- |
| 0:2 and -1: | 0, 1, 9 | 9 | rejects |
| 0:2 and -2: | 0, 1, 8, 9 | 8, 9 | rejects |
| 0:2 and 2:4 | 0, 1, 2, 3 | 0, 1, 2, 3 | passes |
| 8: and -3: | 7, 8, 9 | 7, 8, 9 | passes |
| 0:2 and 4:5 | 0, 1, 4 | rejected gap | not attempted |

When the intended contract really is a deduplicated ascending union,
resolve each range against the actual document length first, then
supply the resulting explicit index list to the writer. Use an
independent expected sequence, not the potentially faulty addition
result, for acceptance. That control passed all five cases on each
version. This is not suitable for a selection contract that preserves
duplicates or user-specified order; use an explicit ordered list there.
A positive gap rejection is expected for a single contiguous range;
the two silent losses are the reported problem, not the rejection.

Run with the optional dependencies used above (pypdf, PDFium,
Pillow and ReportLab):

    python examples/pdf_range_replay.py

The replay creates and removes its own temporary synthetic PDFs,
returns no page contents, and does not modify input documents or
pypdf. A future corrected release may report a different addition
result. The explicit-merge receipt is required to pass.

## Verify a selection from one reference PDF

When the approved delivery is a specific ordered selection, compare
directly with the original reference document rather than manufacturing
an expected subset with the same potentially faulty writer:

    python examples/pdf_merge_receipt.py delivered.pdf original.pdf --reference-pages 10,1,10

Use one-based **physical page positions** (not PDF navigation labels),
comma-separated without spaces. Repeats and order are preserved exactly.
The option requires exactly one reference document and respects the
existing 200-page budget on the source and candidate, even when the
selected subset is smaller. The report records the approved positions.
By default only rendered samples are compared; use the existing
label option only when the original navigation labels must be preserved.

The actual integration test creates ten fictional pages, with a
candidate containing positions 10, 1, 10; the receipt passes. A
same-count reorder (1, 10, 10) and a shorter selection both fail; invalid
positions and multiple reference PDFs exit 2. No source file is changed.

## Optional: preserve exact extracted text per physical page

Where the approved delivery must preserve searchable text as well as
the visible samples, use:

    python examples/pdf_merge_receipt.py delivered.pdf original.pdf --require-extracted-text

The option compares SHA-256 digests of exact UTF-8 strings returned by
PDFium's text extraction, separately at every ordered physical page.
It adds `different_extracted_text_positions` (one-based) without
emitting text or digests. It can be combined with `--reference-pages`
and `--require-page-labels`. Unchanged empty extracted text is allowed;
the option does not require OCR to exist. At most two million reported
PDFium characters are examined on each side of the comparison, including
the full source document before an explicit subset is selected.

In the [actual two-engine searchable-text replay](PDF-SEARCHABLE-TEXT-REPLAY.md),
a synthetic swapped and missing text layer passed raster-only acceptance
but failed this optional check. A correct delivery and a repeated ordered
subset passed. The seven PDF receipt tests passed locally with PDFium
5.13.0 and ReportLab 4.4.10; the targeted integration test is also required
in the configured Ubuntu CI. This does not prove text correctness, OCR
quality, accessibility, reading order or equivalence across extractors.
Use only when exact extraction is part of the intended delivery.

## Verify every repeated page's annotation declarations

[pypdf #4745](https://github.com/py-pdf/pypdf/issues/4745) reports
that `append` and `merge` can silently leave earlier copies of a
repeated page without annotations. Independently reproduced with
fictional two-page PDFs, each containing one text note and one URI
link. In pypdf 6.21.4 and 7.4.2, 16 actual deliveries per version
cover four selection rosters and four operations. All 32 have the
expected page rasters **without annotations**. Six per version lose
both annotations on the earlier copy; distinct pages, separate
append calls and add_page controls preserve these fixture declarations.
PyMuPDF 1.26.6 independently confirms note text and URI per page.

```sh
python -m examples.pdf_annotation_occurrence_receipt source.pdf candidate.pdf --reference-pages 1,2,1 --source-sha256 APPROVED_SHA256
```

This separate checker verifies a pinned source's occurrence-by-occurrence
ordered annotation declarations (subtype, rectangle, flag bits, literal
note text or URI digest; see the simple Square and vertex extensions below). It preserves duplicate page positions, rejects
same-count wrong note/URI values, and reports only mismatch positions
and counts. Unsupported annotation subtypes, internal destinations,
encrypted inputs and excessive sizes are refused. No annotations,
links or files are executed or changed. This is not an annotation
appearance, form-widget ownership, PDF/A or semantic link-validity
check; combine with the rendered-page receipt when appropriate.
Neither producer workaround is claimed safe for every PDF structure.

Native replay: `python -m unittest examples.test_pdf_annotation_occurrence_receipt`
with pypdf, PyMuPDF and reportlab available.

## Flat form widgets: page presence is still not field ownership

A second fictional two-page source uses one terminal text field on every
page. In both installed pypdf versions, all 32 delivery rasters excluding
annotations match. Twelve append/merge results omit earlier widgets.
Six separate-append deliveries preserve every visible widget occurrence
but reuse the *same indirect widget object* on two physical pages.
Eight add_page deliveries also preserve occurrences but omit canonical
field registration. These are distinct ownership failures.

```sh
python -m examples.pdf_widget_occurrence_receipt source.pdf candidate.pdf --reference-pages 1,2,1 --source-sha256 APPROVED_SHA256 --suffix-position
```

The separate checker verifies explicitly approved flat widget name/value,
rectangle/flags, each page occurrence, unique indirect widget identity,
its page pointer, and exact root /Fields registration with distinct
canonical names. `--suffix-position` explicitly chooses unique names
`original__page_N`; omit it to require unchanged names. A control
built from fresh readers with distinct names passed all four selections
in both versions (eight additional deliveries), independently confirmed
by PyMuPDF. An equal-count changed value is rejected.

The checker does not modify files, infer permission to rename fields,
or claim form appearance, JavaScript, actions, nested fields,
XFA, shared logical fields or interactive editing behavior. Unsupported
forms are refused. This is a narrow independently named terminal
text-widget delivery contract, not general PDF form repair.

### Simple rectangle annotation declarations

The same per-occurrence annotation receipt additionally accepts simple
`/Square` annotations with a rectangle, flags, and absent or explicit RGB
stroke/fill declarations. It compares exact numeric values and distinguishes
absent colors from explicit colors. Any other Square declaration fields
(including appearance stream, opacity and border style) are unsupported,
so the result is unavailable rather than silently accepted. This is not a
rendering, page-reference ownership or PDF appearance equivalence check.

Two pypdf releases (6.21.4 and 7.4.2) each exercised eight real repeated
page exports containing Square/Text notes and four occurrence rosters;
the receipt's page discrepancy positions matched independent PyMuPDF
annotation observations. Separate single-page calls preserved the tested
rosters; a control with unchanged annotation counts and changed fill was
reported as different. Existing Text/URI and widget checks remain intact.

```sh
python -B -m unittest examples.test_pdf_square_occurrence_receipt
```

### Polygon and polyline vertex declarations

The same receipt now checks a narrow geometry-only subset of
`/Polygon` and `/PolyLine`: ordered decimal coordinate pairs, annotation
intent, rectangle, subtype and flags. Unsupported appearance, border or
other annotation declarations are refused. Numeric comparison is over
decoded pypdf values, not lexical spelling or arbitrary-precision PDF
token parsing. It does not validate rendered appearances or drawing
accuracy.

In [pypdf #4770](https://github.com/py-pdf/pypdf/issues/4770) the author
already plans a fix. Independently construct the approved PDF using
explicit float coordinates rather than the high-level Polygon/PolyLine
constructors, and compare its declarations with the producer's file.
With native pypdf 6.21.4 and 7.4.2, each 24-case synthetic replay preserves
rectangles and counts but 20 fractional vertex rosters differ; four
integer controls match. The approved-source replay checks all 24 exact
rosters and rejects deliberately reordered vertices and unsupported
declarations. This is local evidence, not a production prevalence estimate.

```sh
python -B -m examples.pdf_vertex_occurrence_replay
python -B -m unittest examples.test_pdf_vertex_occurrence_receipt
```

Captured decoded declarations and results:
[6.21.4](pdf-vertices-6214-observed.json),
[7.4.2](pdf-vertices-742-observed.json).
No files are modified by the receipt. The source PDF must represent the
independent approved coordinates, not be made with the same lossy
constructor and then accepted as its own reference.
