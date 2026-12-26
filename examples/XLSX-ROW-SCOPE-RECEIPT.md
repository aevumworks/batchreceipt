# XLSX row scope and CSV delivery are different from row count

When exporting a review worksheet, decide whether the intended CSV
contains all records or only physical rows not marked hidden in the
approved file. Do not assume a general spreadsheet reader applies
the saved row visibility state.

```sh
python -m examples.xlsx_row_scope_receipt approved.xlsx delivered.csv --sheet Report --xlsx-column 1 --first-row 2 --last-row 7 --csv-column id --selection not-hidden
```

Give an explicit sheet, one-based physical ID column and inclusive
physical data row range (excluding the header), and an exact CSV column
header. IDs must be unique, nonempty literal text cells, not numbers with
display formats or formulas. Select `all` if hidden rows are intended to
be included, or `not-hidden` to exclude rows with saved hidden flags.
Order is not checked. Reports physical worksheet row numbers and CSV
data-record indices, not IDs. Exit 0 matches, 1 differs, 2 unavailable or
invalid. Local trusted workbooks/CSV only; bounded to 8 MiB each,
64 MiB total declared XLSX expanded size, 10,000 selected rows.

## Actual replay

With openpyxl 3.1.5 and pandas 2.2.3, an authored workbook contains six
unique literal IDs, with physical rows 3, 5 and 7 marked hidden.
`pandas.read_excel(..., dtype=str).to_csv(..., index=False)` outputs all
six rows. An independently authored three-ID CSV has just rows 2, 4, 6.

| Candidate | all | not-hidden |
| --- | --- | --- |
| Actual pandas six-record export | pass | fail (three excluded rows delivered) |
| Independent three-record selection | fail (three missing) | pass |

```sh
python -m unittest -v examples.test_xlsx_row_scope_receipt
```

The reader's full-table behavior is expected, not a pandas bug.
This check uses stored row `hidden` metadata only, not live Excel
display behavior, evaluated AutoFilter criteria, hidden sheets/columns,
zero-height or outline rendering. It verifies only ID membership, not
the values in other columns. Hidden rows are not a privacy or access
control mechanism. If data must not be sent, verify the delivery scope
before sharing the file; do not upload source/receipt to a third party.
