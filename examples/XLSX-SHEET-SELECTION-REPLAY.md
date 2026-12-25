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

## Even correct row keys and identifiers do not prove the chosen revision

A second replay uses the same identifiers in the old and current
sheets. The two integer amounts are swapped between stable row keys
in the archive. The original independently approved CSV contains
the current associations.

```sh
python examples/xlsx_sheet_handoff_replay.py
python -m unittest discover -s examples -p 'test_xlsx_sheet*replay.py' -v
```

The actual runs use the same libraries and compare real pandas CSV
exports with the existing BatchReceipt checks. The archive is placed
first, either visible or hidden; Current is active. All four runs
have 2 records, total 30, literal IDs, and no missing or extra keys.

| Archive state / selector | XLSX literal-ID review | CSV row-key review | CSV ID review | CSV exact amount association review |
|---|---:|---:|---:|---:|
| Visible / default | 0 | 0 | 0 | 2 |
| Hidden / default | 0 | 0 | 0 | 2 |
| Visible / explicit Current | 0 | 0 | 0 | 0 |
| Hidden / explicit Current | 0 | 0 | 0 | 0 |

The table counts rows flagged for review, not a claim of all
possible spreadsheet errors. Repeated execution gave identical
JSON. Both integration tests passed. A field check applied to
independently approved canonical integer CSV text catches each
wrong association, even though the identifier and grain checks
correctly report no differences for their narrower contracts.

For this exact-text fixture, the existing comparison can be composed
as follows:

```sh
python examples/id_receipt.py approved.csv delivered.csv --key Row --id Amount --allow-repeated-ids
```

This use compares exact canonical amount strings keyed by unique
Row, while permitting repeated values. It is only appropriate
when exact text representation was approved; it does not implement
decimal precision, currency conversion, numeric tolerance, or a
general spreadsheet calculation audit. No extra verifier is needed
for this controlled contract. Retain explicit sheet selection as
well as final association acceptance.
