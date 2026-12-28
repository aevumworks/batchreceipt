# Chart source ranges can disagree while worksheet cell data is unchanged

A workbook can contain identical tabular data and a chart that points to a different category or numeric series. This small read-only comparison follows the selected worksheet's drawing relationship and its single attached chart, then compares explicit local absolute category and value references in declared series order.

```sh
python -m examples.xlsx_chart_binding_receipt approved.xlsx delivered.xlsx --sheet Data
```

Exit 0 means the selected declarations agree; 1 means changed or missing; 2 means the selected comparison is unavailable. It supports one ordinary bar or line chart, explicit local absolute ranges, and an unambiguous series order. It is not a chart renderer or formula engine, and does not inspect chart cached values, series headings/styles, axes, visibility, number formats, titles, dynamic references, combined charts, or displayed results.

The synthetic native experiment uses XlsxWriter 3.3.5 and openpyxl 3.1.5. One unchanged comparison passes; five changed comparisons fail (numeric series range, category range, series order, chart family, missing chart). Worksheet cell XML data is byte-identical in all six comparisons; openpyxl independently reads attached charts and each delivered series value reference. No input file is edited, and no external destinations are resolved.

```sh
python -m unittest examples.test_xlsx_chart_binding_receipt -v
```

For multiple declaration checks against one independently pinned approved snapshot, use the [combined receipt](XLSX-DECLARATION-RECEIPT.md#chart-binding-and-print-scope-on-the-same-approved-bytes) with `--check chart-binding --check print-scope`.
