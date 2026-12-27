# Check stored worksheet filter ranges and criteria

An Excel → DataFrame → Excel round trip can preserve **all values** yet
remove the worksheet's filter range and criterion list. A changed range
or criterion is also separate from the data itself.

```sh
python -S -B -m examples.xlsx_filter_receipt approved.xlsx received.xlsx --sheet Report
```

This dependency-free, read-only receipt compares a single explicit
worksheet AutoFilter range and ordinary stored value-list criteria,
resolving the worksheet by exact name and workbook relationships.
It distinguishes absent/changed range from absent/changed column
criteria (including stored button/blank attributes). Value order and
column order are ignored; value strings and literal attributes are
compared exactly. Criteria are not printed. Exit 0 matches, 1 differs,
2 means unavailable. The reference must have an explicit filter;
unsupported criterion types, sort declarations, duplicate/out-of-range
column declarations and ambiguous/oversized XLSX inputs are refused.
No evaluation of filters, display rows, table filters, defined names or
data values; separate row visibility and value checks are needed.
Not a general XLSX validator or proof of viewer behavior.

## Actual generated workbook

With openpyxl 3.1.5 and pandas 2.2.3, six invented rows
(ID, Status, Count; Count total 21) survived each experiment. DataFrames
are identical in all variants; the stored declarations differ.

| Actual delivery | Range status | Criteria status |
|---|---|---|
| Ordinary openpyxl save | same | same |
| Range ends at row 4 instead of 7 | changed | same |
| One criterion changed | same | changed |
| pandas `to_excel` | missing | missing |
| Sheet and value-list order changed | same | same |

The native regression verifies actual CLI exit status, unchanged input
bytes, omitted reference refusal, unsupported filter types, and invalid
column IDs. It does not determine which rows Excel would display.

```sh
python -m unittest examples.test_xlsx_filter_receipt -v
```
