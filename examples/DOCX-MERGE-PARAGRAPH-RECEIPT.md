# Meaningful paragraphs during same-row DOCX merge

[python-docx issue #1663](https://github.com/python-openxml/python-docx/issues/1663)
reports loss of paragraphs with no direct run during a table merge.
The native replay tests a separate invented three-cell table, not user documents:
six paragraph kinds, three cell positions, one or two paragraphs in the
selected cell. The two tested versions (1.1.2 and 1.2.0) each lose meaningful
paragraphs in 15 of 36 merges. Five categories lose three cases each:
hyperlink, inline content control, tracked insertion, bookmark-only and
styled empty paragraphs. Ordinary text is retained in every control.

A narrow staged adapter adds temporary empty direct runs to meaningful
paragraphs so the native merge does not mistake them for empty. It then
removes its own markers and checks the ordered, canonical paragraph XML
both before saving and after reopening the output. All 72 staged controls
match; nested tables and previously merged cells are refused.

`retained_merge(source_bytes, table_index)` accepts an entire one-row,
unmerged table with direct paragraph blocks only, using python-docx and
lxml. It returns new DOCX bytes, never changes the input. This is a
paragraph-subtree retention check, not preservation of cell formatting,
general package fidelity, document rendering, or relationship semantics.
Use only trusted local DOCX input. Do not use for arbitrary table geometry.

Run `python -B examples/docx_merge_paragraph_native.py` with python-docx
1.1.2 or 1.2.0. Compare the corresponding recorded JSON.

## Stage and independently review an approved source file

Compute and retain the SHA-256 of the **approved original** DOCX independently
before editing. Use the zero-based top-level body table ordinal.

    python examples/docx_merge_paragraph_delivery.py produce original.docx merged.docx --table-index 0 --source-sha256 APPROVED_SHA
    python -S examples/docx_merge_paragraph_delivery.py verify original.docx merged.docx --table-index 0 --source-sha256 APPROVED_SHA

Production requires python-docx; verification needs only the standard library.
The verifier reads actual ZIP/XML independently of the adapter and compares
the ordered expanded-name paragraph subtrees and exact merged grid span.
The private staged file must pass before publishing with an exclusive
same-filesystem hard link; existing destination files remain unchanged.
No claim of relationship, rendering, other-table or package-wide equivalence.
Only bounded trusted UTF-8 Word packages with a complete one-row table and
direct paragraphs are supported; filesystems without hard links fail closed.

On python-docx 1.1.2 and 1.2.0, 24 actual source/candidate pairs test four
paragraph types at all three cell positions; 18 native merges fail the
independent receipt, while all 24 staged merges pass. Each also refuses a
wrong source pin, wrong table index, corrupted grid span, changed paragraph
order and existing destination. See `docx-merge-delivery-112.json` and
`docx-merge-delivery-120.json`; replay with
`python examples/docx_merge_delivery_native.py`.

### No-install native document trial

[Download the fixed delivery kit](docx-merge-delivery-kit.zip) (9,791 bytes,
SHA-256 `065098adf2a4f9493e17ed31ae5e43c733e14e320ad6b978cd1ec1bf1100e7b1`).
Extract and follow README.md. The invented minimal package was read and
saved by native python-docx. Its correct merge, raw lossy merge, reordered
paragraphs and wrong grid span are all actual DOCX files. Only the first
passes. The included verifier uses only Python 3.10+. The builder normalizes
ZIP metadata without changing member XML; rebuilding on local python-docx
1.1.2 and 1.2.0 produced identical kit bytes. Compression library differences
could change archive bytes across platforms. The optional producer
regenerates a correct candidate, preserving existing outputs.
