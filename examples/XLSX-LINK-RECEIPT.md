# Unchanged spreadsheet cells do not establish unchanged hyperlinks

A report cell can still display "Open report" while its stored target
points to a previous revision or no longer has a hyperlink at all.
Compare approved and delivered XLSX cells independently of ordinary
text-value equality:

```sh
python -m examples.xlsx_link_receipt approved.xlsx delivered.xlsx --sheet Report --key-column 1 --link-column 2 --first-row 2 --last-row 3
```

Specify the same sheet name, one-based physical columns and inclusive
physical row range in both files. Row IDs and link labels must be
literal nonempty text; duplicate IDs and formula cells are rejected.
Blank pairs may be absent. Rows are matched by ID, so reordering is
allowed. The check compares the stored cell label and exact hyperlink
destination fields (`target`, `location`), or absence. An approved
scope must have at least one explicit stored hyperlink. Exit 0 matches,
1 differs, 2 means unavailable or invalid. Diagnostics contain row
numbers and field names rather than URLs or IDs. Inputs are trusted
local files, at most 8 MiB each, 64 MiB declared expanded XLSX size,
and 10,000 selected rows.

## Actual native spreadsheet roundtrip

With openpyxl 3.1.5 and pandas 2.2.3, an authored workbook contains
two identical-looking text labels across variants. One stored external
hyperlink points to an invented `example.invalid` address; the other
stores an internal location in a fictional worksheet.

| Delivery | Ordinary pandas cell values equal | Link receipt |
| --- | --- | --- |
| Exact workbook copy | yes | pass |
| External target changed only | yes | fail: target |
| Internal location changed only | yes | fail: location |
| External hyperlink removed only | yes | fail: presence |
| Actual pandas read_excel / to_excel roundtrip | yes | fail: both absent |

The formula-link control returns unavailable, rather than attempting
to evaluate a formula. The actual dataframe export preserves the
cell values but does not preserve these stored hyperlink objects.
This is expected behavior of the tabular writer, not a library bug.

```sh
python -m unittest -v examples.test_xlsx_link_receipt
```

The verifier never opens, fetches or follows hyperlinks and does not
modify either workbook. Equality is the literal stored destination,
not URL normalization, endpoint availability, path resolution, target
safety, tooltip/style fidelity or live Excel navigation. Keep private
workbooks local.
