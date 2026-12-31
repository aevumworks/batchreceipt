# Bilingual PDF table delivery receipt

A correct table size and numeric fields do not guarantee that text inside
each cell is in the approved logical order. Compare an independently
approved **visual-column-ordered** matrix with the detected table result.
The rectangle extractor is a separately reported control, not ground truth.

The synthetic study is motivated by
[PyMuPDF #5404](https://github.com/pymupdf/PyMuPDF/issues/5404).
On PyMuPDF 1.26.6, a generated 4-by-3 table retained identifiers and amounts;
all three bilingual Arabic description cells changed order. Under an
explicit presentation-form-only policy, the cell rectangle results matched
the approved text, while table extraction still failed. A native 2.3 read of
that same generated PDF produced a five-column layout and failed shape
comparison in both extractors. This is one controlled fixture; neither
result establishes that rectangle extraction always works or that all PDFs
exhibit these behaviors.

## Use on a trusted local PDF

```sh
python -m examples.pdf_cell_text_receipt approved.json delivered.pdf --page 0 --table 0
```

The approval is a nonempty rectangular JSON matrix of literal strings.
Specify page and table indices explicitly. Exit 0 means the table output
matches, 1 a difference (regardless of rectangle result), 2 unavailable.
Use `--allow-arabic-presentation` only when the approval accepts Arabic
presentation-form compatibility mapping. It does not reverse words, strip
whitespace, normalize non-Arabic identifiers, or substitute clipped text.
Scope: trusted PDFs, 8 MiB input, 10,000 bounded cells; the limits are not
a sandbox. Not a visual, PDF integrity or comprehensive language validator.

## Replay

```sh
python -m examples.pdf_cell_text_replay --generate sample.pdf
python -m examples.pdf_cell_text_replay --pdf sample.pdf
```

Generate using PyMuPDF 1.26.6 and read the same local PDF using 2.3 separately.
The archived JSON preserves exact code points and separately records shape
and cell verdicts. Native CI exercises the reproducible 1.26.6 path.
