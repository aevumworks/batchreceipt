# Autofilter boundary errors in wide pandas exports

[pandas issue 73381](https://github.com/pandas-dev/pandas/issues/73381)
reports 27-column XLSX exports extending the AutoFilter from AA to BA.
We used actual pandas 3.1.2, openpyxl 3.1.5, XlsxWriter 3.3.5 and
NumPy 2.3.5, with fourteen column/offset cases and two row offsets,
including Z/AA, ZZ/AAA and the final legal XFD column.

Each engine wrote 28 native and 28 explicit-boundary controls:
112 real XLSX workbooks. In **each engine**, 20/28 native ranges were
wrong but otherwise valid, two more were invalid (openpyxl) or missing
(XlsxWriter) at the sheet limit, and six matched. All 112 had the exact
expected headers and data values when read by openpyxl; all 56
explicit-boundary controls passed. No genuine workbook or Excel UI
was used.

## Independent range receipt

For a flat, nonempty export with one header row and no index column,
an independently approved plan declares the exact worksheet, zero-based
start row/column, data row count (excluding header) and column count:

```json
{"sheet":"Report","start_row":0,"start_col":0,"data_rows":1,"columns":27}
```

```sh
python -S -B -m batchreceipt --verify-xlsx-filter-bounds received.xlsx approved.json --require-plan-sha256 APPROVED_HEX
```

The expected range is A1:AA2, computed from the explicit geometry,
not the delivered filter or worksheet used range. The receipt checks
the exact stored worksheet AutoFilter reference and distinguishes
missing, invalid and changed ranges. It is read-only, does not
evaluate cell values, table filters, criteria or Excel display,
and does not infer header/index/MultiIndex layouts. Exit 0 matches,
1 differs, 2 unavailable.

A producer-side control is to disable pandas autofilter, then set
the approved range directly on the selected writer before closing
(openpyxl `worksheet.auto_filter.ref`; XlsxWriter `worksheet.autofilter`
with explicit zero-based numeric endpoints). This was independently
verified for the tested layouts. Do not overwrite an original workbook
without approval: filter-only receipt is not a full workbook validator.

```sh
python -S -B -m unittest examples.test_xlsx_filter_bounds
python -B -m examples.xlsx_filter_bounds_replay
```

The first command needs no spreadsheet dependency and tests every
legal column conversion from A through XFD.
