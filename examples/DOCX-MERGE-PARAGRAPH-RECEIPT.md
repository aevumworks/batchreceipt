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
