# Equal XLSX data does not establish equal conditional warnings

A recipient who scans a report for red exceptions can depend on formatting
logic, not just its data. Microsoft's
[conditional-formatting guidance](https://support.microsoft.com/en-gb/excel/use-conditional-formatting-to-highlight-information-in-excel)
describes composition of nonconflicting rules and Stop If True.
[SpreadsheetML priority](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-conditional-formatting)
is distinct from physical XML element order.

## Replay

```sh
python -m pip install XlsxWriter==3.3.5 openpyxl==3.1.5 pandas==2.2.3
python -m unittest -v examples.test_xlsx_conditional_rule_replay
```

The test writes one fictional workbook (values −1, 6, 10). It creates
three variants by changing only the sheet's conditional-formatting XML
block. Every other part, including styles.xml, is byte-identical;
the DataFrames are identical on native pandas read-back. An independent
openpyxl parser reads the ranges, numeric priorities, predicate, thresholds,
stop flag and referenced differential font/fill. The test does not
modify any existing workbook.

| Actual workbook | Rule 1 (>5, amber fill) | Rule 2 (>7, red font) | Predicted cue for 10 under documented composition |
| --- | --- | --- | --- |
| Approved | priority 1, no stop | priority 2, no stop | red on amber |
| Stop flag only | priority 1, stop | priority 2, no stop | black on amber |
| Reverse physical XML order only | priority 1, no stop | priority 2, no stop | red on amber |
| Swap numeric priorities in stop variant | priority 2, stop | priority 1, no stop | red on amber |

The first two rule columns are verified **declarations**, not rendered
pixels. The last column is a prediction based on documented semantics
for this narrowly chosen pair of ordinary greater-than rules. No Excel
or LibreOffice renderer was run; this is not evidence of a viewer bug
or of identical rendering across office programs.

Use an explicitly approved ruleset and resolved differential styles when
checking a report that depends on warning colors. Compare actual observed
rendering separately if visual acceptance matters. Formula, extension,
icon-set and other rule types are outside this experiment. The current
combined workbook declaration receipt does not check conditional formatting.
