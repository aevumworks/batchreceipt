# Check identifier storage after exporting CSV to XLSX

For identifier columns, formatting a numeric cell as text is not the same
as storing the original digits as a string. [Microsoft documents the
15-digit Excel numeric precision limit](https://support.microsoft.com/en-us/excel/excel-specifications-and-limits)
and [recommends storing long identifiers as text](https://support.microsoft.com/en-gb/excel/format-numbers-as-text?nochrome=true).

```sh
python -m pip install openpyxl==3.1.5
python examples/csv_xlsx_id_receipt.py original.csv received.xlsx --sheet Sheet --key Row --id ID
```

Specify an independent, unique, nonblank text row key and a nonblank ID
column. The original CSV is read as exact strings; the destination ID
must be a stored nonblank literal string, not a numeric, date, formula,
error, or blank cell. The stable key must remain a literal string, or the
comparison refuses to guess row identity. Column/row order may differ.
Blank workbook rows are ignored. Only one ordinary worksheet of at most
100,000 rows and 512 columns is supported. No display formatting, formula
calculation, numeric tolerance, or identifier uniqueness is inferred.

The JSON receipt reports positions and statuses (not raw keys or IDs).
`csv_record` is the one-based data-record ordinal, not the physical line
number; `xlsx_row` is the worksheet row number. Exit 0 = exact selected
literal delivery; 1 = changed/missing/extra or not-literal row; 2 = invalid
or unsupported input. Neither file is changed.

## Actual serialization experiment

We wrote five fictional IDs (`000123`, `999999999999999`,
`9007199254740992`, `9007199254740993`, `12345678901234567`) with real
openpyxl 3.1.5 and XlsxWriter 3.3.5. The XLSX XML and openpyxl readback
were independently inspected. Converting to Python `int` already removed
leading zeros; writing those integers changed two additional large values
in the stored XML in each writer. Applying the text
number format `@` to those numeric cells made no difference. In both
writers `9007199254740992` and `9007199254740993` were serialized as the
same numeric value; storing the IDs as literal strings preserved all five.

| Writer | Storage | Actual changed exact IDs | Rows flagged by receipt |
| --- | --- | ---: | ---: |
| openpyxl | numeric | 3/5 | 5/5 |
| openpyxl | numeric with `@` format | 3/5 | 5/5 |
| openpyxl | literal text | 0/5 | 0/5 |
| XlsxWriter | numeric | 3/5 | 5/5 |
| XlsxWriter | numeric with `@` format | 3/5 | 5/5 |
| XlsxWriter | literal text | 0/5 | 0/5 |

The receipt flags even the two numerically unchanged IDs because the
contract requires literal text storage. It verifies delivery, not whether
all actual Excel applications would render a number identically. This
synthetic writer/readback study did not open Excel itself. It does not
assert that the documented Excel 15-digit behavior is the same algorithm
used by these two Python writers. XlsxWriter is an independent research
control, not a requirement for the receipt.

Run the openpyxl regression tests:

```sh
python -m unittest discover -s examples -p test_csv_xlsx_id_receipt.py -v
```

## Whole pipeline: a faithful export of an already damaged workbook

To see why the original CSV remains important, compose this receipt with
[the XLSX-to-Markdown text receipt](XLSX-TEXT-RECEIPT.md). The separate
synthetic replay actually uses pandas 2.2.3, openpyxl 3.1.5, tabulate 0.9.0,
and a markdown-it-py 3.0.0 table parser as an independent final-output
control. These are optional research dependencies only.

```sh
python -m pip install pandas==2.2.3 openpyxl==3.1.5 tabulate==0.9.0 markdown-it-py==3.0.0
python examples/identifier_pipeline_replay.py
```

Three records have decimal-like ID strings `0001.20`, `0002.30`, and
`9007199254740993` and region codes `NA`, `N/A`, `JP`. The replay always
writes literal text to the workbook, but in the first arm it converts to
strings **after** ordinary pandas parsing has already changed values.
Turning off tabulate numeric parsing then faithfully exports those wrong
strings. In the second arm the workbook preserves the original literals,
but the ordinary tabulate numeric conversion changes ID strings at export.

| Synthetic arm | CSV → XLSX ID rows | CSV → XLSX region rows | XLSX → Markdown changed rows | Original CSV → independently parsed final table changed rows |
| --- | ---: | ---: | ---: | ---: |
| Coerced intermediate, faithful Markdown | 3 | 2 | 0 | 3 |
| Literal intermediate, coerced Markdown | 0 | 0 | 3 | 3 |
| Literal control throughout | 0 | 0 | 0 | 0 |

The final parsed table retains three rows in every arm. A direct
source-to-final comparison catches both corruptions; the per-stage
receipts identify which leg introduced them. The replay uses temporary
synthetic files only, emits counts, and does not evaluate real financial
or personal data. It establishes these chosen controls, not a population
failure rate or a universal fix for all export tools.
