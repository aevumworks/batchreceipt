# Equal chart bindings and cell values do not preserve display declarations

The [XlsxWriter chart documentation](https://xlsxwriter.readthedocs.io/chart.html#chart-show-blanks-as)
describes displaying blank data as a gap, zero or connecting the line;
[hidden data](https://xlsxwriter.readthedocs.io/chart.html#chart-show-hidden-data)
is a separate option. A report handoff may retain the same data ranges
and hidden rows while losing an explicit chart declaration.

For a small trusted XLSX with a single attached ordinary line/bar chart
on the selected worksheet, review independently approved bytes:

```sh
python -S -B -m examples.xlsx_chart_display_receipt approved.xlsx received.xlsx --sheet Report --require-approved-sha256 APPROVED_SHA256
```

The receipt reports exact selected chart binding agreement and literal
`plotVisOnly` (visible cells only) and `dispBlanksAs` declarations.
It distinguishes a missing element from an explicit Boolean or blank
mode; explicit Boolean XML spellings are normalized, but it does not
infer the effective default of an omitted element in Excel. A changed
literal declaration is evidence for review, not proof of changed pixels.
It compares exact approved workbook snapshots, does not change files
or evaluate charts. Exit 0 matches, 1 differs, 2 unavailable.

Use it with other independent checks on one pair of snapshots:

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx received.xlsx --sheet Report --check chart-binding --check chart-display --require-approved-sha256 APPROVED_SHA256
```

## Actual native comparison

XlsxWriter 3.3.5 produced six real line-chart workbooks, crossing the
hidden-data option with the gap, zero and span blank display settings.
Each has identical cell values and source references, a hidden source
row and a blank source value. All 36 pairwise chart-binding comparisons
agree; the literal display receipt matches exactly the six diagonal cases.

Openpyxl 3.1.5 loads all six and saves them anew:

| Source options | Literal declarations changed on resave |
| --- | --- |
| Visible only, gap | display blanks absent → explicit gap |
| Visible only, zero or span | none (2 cases) |
| Show hidden data, gap | visible-only absent → true; blanks absent → explicit gap |
| Show hidden data, zero or span | visible-only absent → true (2 cases) |

The native reader reports `visible_cells_only=True` for both initial
XlsxWriter settings because the hidden-data setting omits the element.
A positive control explicitly sets `visible_cells_only=False` in the
openpyxl chart; that explicit Boolean survives a second native save.
The fixtures' cell values, hidden row flags and chart bindings agree
after all six round trips. The experiment does not establish an
individual Excel or LibreOffice renderer's treatment of omission,
chart cache equivalence or actual plot appearance.

```sh
python -m pip install XlsxWriter==3.3.5 openpyxl==3.1.5
python -B -m examples.xlsx_chart_display_replay
python -B -m unittest examples.test_xlsx_chart_display_receipt
```

[Native observations](xlsx-chart-display-observed.json) are compared to
fresh native writer output in CI.
