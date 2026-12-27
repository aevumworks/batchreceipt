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

## Opt-in default-normalized comparison across actual writers

```sh
python -S -B -m examples.xlsx_filter_receipt approved.xlsx received.xlsx --sheet Report --normalize-defaults
```

The default remains literal declaration comparison. The optional policy
applies three boolean defaults from the official [ECMA-376 Part 4,
5th edition (December 2016)](https://ecma-international.org/publications-and-standards/standards/ecma-376/)
Transitional schema, `sml.xsd`: `CT_FilterColumn` hiddenButton=false,
showButton=true, and `CT_Filters` blank=false. Boolean lexical forms
0/false and 1/true are equivalent. Calendar/date-group filtering is outside
the supported ordinary value-list scope. The result still reports whether
literal declarations match.

An actual openpyxl 3.1.5 workbook declares all three defaults while
XlsxWriter 3.3.5 omits them for the same filter range/list. All values
match. With lxml XMLSchema attribute-default insertion, the official
Transitional schema validates both generated worksheet XML documents
and inserts the omitted defaults. The explicit and inserted values
differ only in boolean spelling. The optional receipt matches this
case, while the original literal receipt rejects it. Changing a hidden
button or the blank criterion to true is still detected.

The official Part 4 archive SHA-256 was
`bd25da1109f73762356596918bf5ff8b74a1331642dba5f1c1d1dfc6bed34ecd`,
its nested `OfficeOpenXML-XMLSchema-Transitional.zip` contained
`sml.xsd` SHA-256
`495debc8fa967b77ed37799747b049832f2c95b2ecdb9f19ddcd68f8c9f96ab9`.
The receipt does not redistribute or need this schema at runtime.
This is a scoped schema declaration comparison, not actual Excel filtering
or display equivalence across applications.

For one snapshot-pinned receipt alongside independently selected print,
validation, merge and navigation checks, see the
[combined declaration receipt](XLSX-DECLARATION-RECEIPT.md#filter-and-print-declarations-on-the-very-same-snapshots).
