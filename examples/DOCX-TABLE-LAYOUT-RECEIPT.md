# A correct Word table can lose its page-flow contract

A real python-docx 121-row example has the same ordered cell text before and after removing the repeat-header declaration. LibreOffice PDF conversion produces four pages in both cases; the original header appears on all four, while the modified one appears only on page one.

An actual Pandoc 3.1.11.1 DOCX-to-DOCX round trip preserved the two declared repeating header rows but dropped all 119 explicit non-splitting row declarations in a separate example. This is an observed round-trip scope difference, not a claim of a general Pandoc defect. In a controlled long-row example, changing **only** the non-splitting declaration moved start/end markers from the same page to different pages, while both PDFs still had two pages. The Pandoc round trip of this long row lost the declaration but happened to preserve the start/end page association.

The standard-library receipt checks direct main-document table rows and their ordered cell/paragraph text bindings with exact explicit repeat-header and non-splitting declarations. It distinguishes absent, explicit true and explicit false, normalizing equivalent on/off aliases. It reports locations and declarations but not text. Nested or wrapped tables/rows are refused. This deliberately does not resolve styles, determine effective or contiguous header behavior, render pages, validate other stories, or establish full Word fidelity.

```sh
python -S -m examples.docx_table_layout_receipt approved.docx delivered.docx --require-approved-sha256 <independent-approved-sha256>
```

Exit 0 means selected declarations and row text bindings match; 1 means mismatch; 2 means unavailable or invalid. Compare trusted, settled local files only. The approved digest must be independently established, not computed from an untrusted candidate.

```sh
python -S -B -m unittest examples.test_docx_table_layout_receipt -v
# Optional native writer test, with python-docx installed:
python -B -m unittest examples.test_docx_table_layout_receipt -v
```
