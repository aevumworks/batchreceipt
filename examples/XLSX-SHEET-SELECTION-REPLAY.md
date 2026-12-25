# Worksheet selection is a necessary part of an Excel delivery contract

An exported workbook may retain archived and current worksheets,
with the same record count and total amount on each. The first
worksheet is not necessarily the sheet a person sees as active.

The [pandas 2.2.3 read_excel documentation](https://pandas.pydata.org/pandas-docs/version/2.2.3/reference/api/pandas.read_excel.html)
specifies positional sheet zero as the default. Selecting a known
sheet name makes the intended data source explicit.

```sh
python examples/xlsx_sheet_selection_replay.py
python -m unittest discover -s examples -p test_xlsx_sheet_selection_replay.py -v
```

Actual repeated experiment on CPython 3.12.16, pandas 2.2.3,
openpyxl 3.1.5 and XlsxWriter 3.3.5. Three fictional workbooks
contain two sheets with different identifiers but identical values.
Current is marked active in every workbook. The archive is first,
last, or first and hidden. Openpyxl reads the workbook state and
pandas reads both the default and explicitly named current sheet.

| Fixture | Active sheet | Default selected data | Explicit Current data |
|---|---|---|---|
| Current first | Current | Current-1, Current-2 | Current-1, Current-2 |
| Archive first | Current | Archive-1, Archive-2 | Current-1, Current-2 |
| Hidden archive first | Current | Archive-1, Archive-2 | Current-1, Current-2 |

Every result has two records and total amount 30. Default selection
returns the wrong records for two fixtures relative to the independently
specified Current sheet. Two runs produced identical JSON; the actual
integration test passed. This is documented positional selection, not
a pandas bug or a claim that hidden sheets are always irrelevant.

In a delivery workflow, bind the independently approved worksheet
identity to the input contract, pass its name explicitly when parsing,
and verify the delivered identifiers as well as counts and aggregates.
Do not infer intent from worksheet order, hidden status, or active
worksheet alone. An expected sheet may legitimately be hidden.
BatchReceipt's CSV/XLSX identifier receipts provide the next check.
