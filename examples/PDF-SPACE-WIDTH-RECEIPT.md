# Preserve approved PDF whitespace under extraction configuration changes

[pypdf #4755](https://github.com/py-pdf/pypdf/issues/4755) describes
unexpected coupling of space-width override and measured text advance.
We created invented one-page Courier PDFs containing four first runs
with different numbers of explicit spaces, then placed a second run at
the exact end or 5/8 pt after it (10 pt font, 6 pt monospaced advance).
The approved literal text uses a space for each positive gap, no space
for a zero gap, under the four tested override policies.

Actual pypdf 6.21.4 and 7.4.2 ran 48 extractions each. All 48 old-version
controls match. New version: default and width 600 match all 24;
width 250 mismatches 3/12 and width 900 mismatches 5/12. Same source
geometry is compared under each option. These are specific synthetic
controls, not a generic inference rule for whitespace in arbitrary PDFs.

```sh
python -S -B -m unittest examples.test_pdf_space_width_receipt
# use a separate environment with either pinned pypdf version
python -B -m examples.pdf_space_width_replay
```

For a trusted local PDF, approve JSON {"page":0,"space_width":600,"text":"A B"}.
The receiver pins both approved plan and PDF bytes, extracts exactly one
page with the declared option, and compares literal codepoints without
normalization. It reports only lengths and first differing index.

```sh
python -B -m examples.pdf_space_width_receipt plan.json file.pdf --require-plan-sha256 PLAN_SHA --require-pdf-sha256 PDF_SHA
```

Exit 0 exact match, 1 mismatch, 2 unavailable. Not OCR, rendering QA,
a sandbox, or proof that the approved text itself is correct.
