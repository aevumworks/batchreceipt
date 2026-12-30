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

## Verify individual approved widths, including narrow tables

The zero-margin fix proposed in [python-docx #1667](https://github.com/python-openxml/python-docx/pull/1667)
does not itself synchronize downstream PDF-to-Word table grids.
Actual pdf2docx 0.5.13 converted nine original ruled PDF fixtures (three
column layouts at zero margins, nonzero margins and a narrower table).
We separately ran installed python-docx 1.2.0 and the pinned proposed fix
`03ecea4f414f2ac84dec56c6b0f1ee0d4868e4c6`. All 18 conversions yielded exactly
one table with the six intended labels. Independent XML measurement shows:

| Zero-margin 600-point unequal table | Approved | Installed | Proposed margin fix |
| --- | --- | --- | --- |
| Grid widths (twips) | 1920, 4080, 6000 | 3040, 3040, 3040 | 4000, 4000, 4000 |
| Preferred cell widths (twips) | 1920, 4080, 6000 | 1916, 4080, 5996 | 1916, 4080, 5996 |

The converter's edge widths differ by four twips in this fixture (0.2 pt).
With that explicitly chosen per-column tolerance, the cells pass all 18
conversions; the grid passes only the proposed-fix zero-margin equal
width case. Equal grids with correct total width still fail unequal
approved column intent. All synchronized grid-and-cell controls pass,
and all equal-width controls on unequal approved vectors fail.

Use the separately approved source vector, not a page width inferred
from the delivered file:

```json
{"column_widths_twips":[1920,4080,6000],"column_tolerance_twips":4}
```

```sh
python -S -B -m examples.docx_table_width_receipt delivered.docx plan.json --require-plan-sha256 SHA256
```

This explicit plan selects the optional vector check. It independently
compares every declared grid width and corresponding ordinary cell
width against the approved vector, with a caller-selected tolerance
from zero to 20 twips. No full-page-width assumption is applied, and
table indentation is not certified by this mode. Floating and nested
tables, merged cells, and unsupported cell-width types remain outside
scope. The older full-width mode and its indentation rejection are
unchanged. These are declaration measurements, not Word/LibreOffice
rendering or a general pdf2docx fix.

The native CI replays both real conversion routes on invented PDFs and
compares `pdf-docx-columns-120-observed.json` and
`pdf-docx-columns-candidate-observed.json`.
