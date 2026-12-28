# PDF merge acceptance: print geometry

A receiver may see every page and all searchable text in the correct order while a print workflow gets different trim and bleed boundaries.

In a native offline replay on Poppler pdfunite 25.03.0, pypdf 6.21.4, two fictional label PDFs with MediaBox 300 × 400 and distinct explicit TrimBox, BleedBox and ArtBox were merged with pdfunite and pypdf. Both merged files passed the existing PDFium page raster and exact text sequence test. The pdfunite output lost the three print box declarations on both pages (the pypdf reader returned its fallback rectangles), whereas the pypdf append output retained all five box values. An independent single-field UserUnit change was also detected. These observations concern the tested versions and fixtures, not all merger versions.

## Use the receiver-side gate

```bash
python -m pip install pypdf==6.21.4
python examples/pdf_print_box_receipt.py merged.pdf approved-first.pdf approved-second.pdf
```

Use independently approved source PDFs in delivery order; do not derive the references from the output under review. The program reads bounded snapshots (64 MiB per file, 256 MiB aggregate, at most 200 pages), records their SHA-256, compares the pypdf-reported MediaBox, CropBox, TrimBox, BleedBox, ArtBox, normalized rotation and UserUnit per position, and reports field names and page indexes. Exit 0 means these selected reader-reported values and page counts match; 1 means mismatch; 2 means invalid input or missing dependency. Missing optional box declarations use the reader's fallback geometry. This does not compare literal declaration presence, certify PDF/X, validate bleed contents, or guarantee equivalence in every renderer or printer. Use it alongside the existing [render/text merge receipt](PDF-MERGE-RECEIPT.md), not instead of it. Numeric equality is based on the selected parser's number representation, not exact lexical PDF decimal tokens. Only use trusted local files; the byte/page bounds are not a sandbox for malicious PDFs.

## Reproduce

Install pypdf, PDFium, Pillow, ReportLab and Poppler's pdfunite, then run:

```bash
PYTHONPATH=examples python -m unittest -v examples/test_pdf_print_box_receipt.py
```

The test independently constructs its references, runs both actual mergers, checks both resulting raster/text sequences, checks six changed page/field pairs, verifies exact and changed-unit controls, three optimized CLI exits, a missing-page control and refusal of an inverted box. It never modifies any selected original PDF or calls a network service.
