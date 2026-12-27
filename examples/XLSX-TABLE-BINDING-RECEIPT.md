# XLSX table declaration acceptance: same cells, changed table boundary

An Excel table has a separately declared name, cell range, ordered column
names and header/total row roles. Data-frame equality does not prove
that references to the original table still select the same inventory.

```sh
python -S -B -m examples.xlsx_table_binding_receipt approved.xlsx delivered.xlsx --sheet Report --table Parts
```

A native fixture built with openpyxl 3.1.5, pandas 2.2.3 and XlsxWriter 3.3.5
observes all seven delivered variants as exactly the same three-record
DataFrame, including all identifiers and values. The independent bounded
OOXML receipt produces:

| Delivery | Table present | Range | Ordered columns | Row roles | Verdict |
| --- | --- | --- | --- | --- | --- |
| openpyxl resave | yes | same | same | same | match |
| Truncated table declaration | yes | changed | same | same | different |
| Rename table | no | missing | missing | missing | different |
| pandas cell export | no | missing | missing | missing | different |
| Native XlsxWriter equivalent | yes | same | same | same | match |
| Renamed declared column, cells unchanged | yes | same | changed | same | different |
| Last record designated totals row | yes | same | same | changed | different |

The real openpyxl reader independently observes the changed range, declared
column and totals role. The inconsistent renamed-column control is deliberately
a declaration discrepancy, not a claim that Excel will accept or calculate it.
Three malformed controls (external part, duplicate column ID, wrong column
count) are unavailable. The actual CLI tests verify unchanged file bytes.

```sh
python -m pip install openpyxl==3.1.5 pandas==2.2.3 XlsxWriter==3.3.5
python -B -m unittest discover -s examples -p test_xlsx_table_binding_receipt.py -v
```

Scope: trusted small stable regular XLSX files, explicit worksheet and ordinary
ASCII table name, direct internal table part bound via sheet relationships,
one rectangular table range, at most 256 declared columns, case-insensitive table
selection, exact ordered column-name text digest, header/totals counts 0 or 1.
A missing selected approved table is unavailable; a missing delivered table
is a mismatch. Outputs do not expose the column labels themselves. Code 0
match, 1 different, 2 unavailable. This checks declaration binding only: not
structured-reference evaluation, cell data values, formulas, filters within
the table, calculated column formulas, table styles, Excel repairs, or
complete OOXML validity. No workbook is modified or opened by Excel.


For a fixed-snapshot comparison and optional independent approved hash pin,
use the [combined declaration receipt](XLSX-DECLARATION-RECEIPT.md) with
`--check table-binding --table Parts`. It can preserve independent statuses
for selected name, filter, print, merge, navigation or validation checks.
