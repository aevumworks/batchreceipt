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

## Check built-in ZapfDingbats width mappings

[pypdf #4756](https://github.com/py-pdf/pypdf/issues/4756) reports missing standard glyph advances when an unembedded Type1 ZapfDingbats font has no explicit Widths entry. Actual independent ReportLab 4.4.10 standard-width data (six glyphs), two sizes and two positive physical gaps yielded 48 invented one-page PDF extraction calls per pypdf version. In both 6.21.4 and 7.4.2, all 24 bare-font metrics differ from the approved advance. The word following the glyph loses its separator in all 24 older bare cases and 18 newer bare cases. All 24 explicitly declared-width controls per version have matching metrics and the separator. The width receipt and separator observations are independent; this does not establish that every whitespace difference has the same cause.

For a trusted local PDF, approve a plan such as `{"page":1,"font":"/F2","widths":{"70":793}}` using an independent standard-font data source, and inspect the selected physical page resource:

```sh
python -B -m examples.pdf_dingbat_width_receipt plan.json file.pdf --require-plan-sha256 PLAN_SHA --require-pdf-sha256 PDF_SHA
```

0 exact approved advances, 1 discrepancy, 2 unavailable. Only explicit ZapfDingbats Type1 resources; the tool reads pypdf's version-specific font metrics, not actual rendering, destination layout or full font conformance. It never rewrites the PDF. No source glyph artwork is embedded; fixtures use standard PDF fonts and an invented word. Replay with `python -B -m examples.pdf_dingbat_width_native` in an isolated environment with pypdf and ReportLab installed.

Try the fixed [plan](pdf-dingbat-demo/plan.json) and two actual invented PDFs: [bare](pdf-dingbat-demo/bare.pdf) and [declared](pdf-dingbat-demo/declared.pdf).

```sh
python -B -m examples.pdf_dingbat_width_receipt examples/pdf-dingbat-demo/plan.json examples/pdf-dingbat-demo/bare.pdf --require-plan-sha256 9b3a165df06802b22042b68a1232ad14b89fd2b50b69a30b47aa62f1abb9a11e --require-pdf-sha256 efb1d3121c3207cc30b2546c94a756d50251ee4d5d82c74e6f3254783b24a1fc
python -B -m examples.pdf_dingbat_width_receipt examples/pdf-dingbat-demo/plan.json examples/pdf-dingbat-demo/declared.pdf --require-plan-sha256 9b3a165df06802b22042b68a1232ad14b89fd2b50b69a30b47aa62f1abb9a11e --require-pdf-sha256 95029d609a6befdc86fd4d620c1471ee7e78c2fdcdcd0cfba13e484f78faec27
```

The bare file reports a wrong advance; the declared file reports the approved 793 units. Neither source is changed.
