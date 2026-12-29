# Explicit zero margins are not missing margins

[python-docx issue #1638](https://github.com/python-openxml/python-docx/issues/1638)
reports that a zero margin is interpreted as a fallback default when
constructing a table. We generated two page widths, four margin pairs
and three column counts (24 documents per version) using actual
python-docx 1.1.2 and 1.2.0. Every old-version table matches the
independently declared full-width grid. In 1.2.0, 18 of 24 differ,
exactly the cases with at least one explicit zero margin.

A separate new-table construction control allocates the intended integer
twips across the columns and assigns the same width to each cell.
All 24 controls per version match the full-width intent exactly.
These are 96 actual documents, not a rendered Word/LibreOffice fidelity
claim. Table text, layout engine fit, floating tables and merged cells
are outside this check.

```sh
python -S -B -m examples.docx_table_width_receipt table.docx plan.json --require-plan-sha256 APPROVED_SHA256
```

Plan: `{"page_width_twips":11520,"left_twips":0,"right_twips":0,"columns":2}`.
This explicitly requests a full-content-width grid, not an arbitrary table
width. A twip is 1/20 point. Selected XML checks compare page/margin declarations,
grid sum, and per-row cell-width-to-grid agreement. A bounded half-twip
per-column rounding allowance is admitted. A missing margin is refused,
never substituted. Scope: one ordinary main-story table in one ordinary
single-column section, zero gutter, no merged/indented/floating table.
No styles are resolved and no pages are rendered; intentional narrower
tables should not use this full-width policy.

Exit 0 matches; 1 differs; 2 evidence unavailable. The checker reads only
the document XML, reports widths/locations without cell text, and does not
modify documents. See the separate [table page-flow receipt](DOCX-TABLE-LAYOUT-RECEIPT.md)
for other layout concerns.

Replay with python-docx==1.1.2 or 1.2.0:
`python -B -m examples.docx_table_width_replay`.
