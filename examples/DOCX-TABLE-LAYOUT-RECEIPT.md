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

## Catch partial insertion after a style error

[python-docx issue #1631](https://github.com/python-openxml/python-docx/issues/1631)
describes an unsuccessful table-style lookup that leaves a table behind.
We exercised python-docx 1.2.0 and the exact public source revision
`e45454602b53e8e572b179ccf1c91093ec9f4ed7` using invented documents,
including ordinary paragraphs as well as tables. For each route, 72 native
candidate insertions and 72 preflight controls cover existing content,
several table sizes, correct/default styles, absent style names and
wrong-type styles. The 36 native style-error cases all modified the body
before raising; a fallback insertion then produced an extra block.
Both preflight controls and valid/default native cases match the intended
single insertion.

The existing row receipt rejects the 18 extra-table cases per route, but
does not inspect the 18 extra-paragraph cases. The opt-in mode
`--include-body-order` also compares the ordered direct paragraph/table
roster and a SHA-256 of each direct paragraph's ordered `w:t` text
projection. All 36 bad native deliveries per route are rejected, and all
108 correct native/preflight deliveries pass against a separately produced
approved single-insertion document.

```sh
python -S -B -m examples.docx_table_layout_receipt approved.docx delivered.docx --require-approved-sha256 SHA256 --include-body-order
python -m pip install python-docx==1.2.0 lxml==6.1.1
python -B -m examples.docx_style_fallback_replay
```

The receipt is a read-only comparison of settled local files. It does not
validate the style itself, runs, tabs, breaks, drawings, effective
formatting, sections, or visual fidelity. Unsupported direct body blocks
or nested/wrapped tables are refused by this scope. Existing default
table-row behavior and output fields are unchanged. The synthetic
preflight example is limited to looking up a requested style's type
before insertion; it is not a general transactional document writer.
