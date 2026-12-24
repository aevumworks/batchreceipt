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
validate PDF structure, hidden text, metadata, signatures, engineering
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
