# The chart's stored data can disagree with identical cells and references

[Chart binding receipt](XLSX-CHART-BINDING-RECEIPT.md) verifies range declarations,
not the chart's stored cached point values. Some consumers may use chart caches
before refreshing them. A literal worksheet snapshot and correct chart references
alone do not establish the delivered chart cache.

The native XlsxWriter 3.3.5 fixture generated five workbooks with byte-identical
worksheet XML and identical category/value references. XlsxWriter's explicit
`values_data` and `categories_data` cache inputs construct four changed cases;
openpyxl 3.1.5 independently reads the stored point indices and values.

| Candidate | Binding-only check | Cache receipt |
| --- | --- | --- |
| Exact | Pass | Pass |
| Numeric 20 becomes 200 | Pass | Reject |
| Category label changes | Pass | Reject |
| Numeric order reverses | Pass | Reject |
| One numeric point missing | Pass | Reject |

This is an actual file-format boundary, not a claim that a spreadsheet program
will display stale values after recalculation. The test exercises the installed
XlsxWriter 3.3.5 chart implementation directly.

```sh
python -S -B -m examples.xlsx_chart_cache_receipt approved.xlsx delivered.xlsx --sheet Data --require-approved-sha256 HEX
python -m unittest examples.test_xlsx_chart_cache_receipt -v
```

Use the independently pinned approved workbook, with a complete chart cache.
The receipt snapshots both bounded files and follows their selected worksheet,
drawing and single ordinary bar/line chart's explicit local absolute reference
relationships. It compares category and value ranges, series order, indexed
cached points and point cardinality. Numeric cache strings are compared exactly
with no IEEE float conversion or Decimal rounding; equivalent decimal spellings
match. It does not evaluate formulas, verify the correctness of the approved cache
against worksheet values, parse rich/multilevel labels, render a chart or edit
inputs. Linear ranges of up to 4,096 points, ordinary bounded finite numeric
values and text caches only. A missing or incomplete delivered cache is a
mismatch against a complete approved cache; malformed metadata is unavailable.
Exit 0 exact selected declarations and caches match, 1 differ, 2 unavailable or
wrong approval pin.
