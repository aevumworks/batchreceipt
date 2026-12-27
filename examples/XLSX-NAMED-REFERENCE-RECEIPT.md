# Equal cells, formulas and saved caches do not establish equal named references

Spreadsheet reports often use a defined name rather than a literal cell
reference. In Excel, [a worksheet-local name can take precedence over a workbook name](https://support.microsoft.com/en-us/excel/names-in-formulas)
in an unqualified reference. The effective binding must be reviewed in the
chosen worksheet's scope, not just the workbook-level name list.

A synthetic XlsxWriter 3.3.5 / openpyxl 3.1.5 replay writes four workbooks.
Each has byte-identical worksheet XML members, a Summary!B2 formula
`=ApprovedTotal`, saved cache `10`, and two Data cells with values 10 and 20.

| Workbook | Global declaration | Summary-local declaration | Selected direct target cell value | Declaration receipt |
|---|---|---|---:|---|
| Approved | Data!$B$2 | absent | 10 | Match |
| Wrong global | Data!$B$3 | absent | 20 | Difference |
| Wrong local override | Data!$B$2 | Data!$B$3 | 20 | Difference |
| Same-target local override | Data!$B$2 | Data!$B$2 | 10 | Difference |

The selected cell value is independently read through openpyxl's decoded
name destinations and worksheet cells, not a recalculated formula result.
The last row keeps the direct target but changes which scope binds it and
would take review rather than being called a current wrong result.

An additional native import/export through the installed **LibreOfficeDev
26.8.0.0.alpha0** using an isolated new temporary profile and separate output
directory preserved all four formulas, global/local name declarations, direct
target values, and saved caches of 10, including the two different targets.
This was a normal command-line import/export, **not a forced recalculation**
and not an assertion about all versions of Calc or Excel. The four input
files remained unchanged.

## Check a selected name in a quiet workbook

From the trusted source directory (standard-library implementation):

```sh
python -B -m examples.xlsx_named_reference_receipt approved.xlsx delivery.xlsx --sheet Summary --name ApprovedTotal
```

Exit 0 means the selected global/local bindings and effective scope and
direct target match; exit 1 means a confirmed declaration difference;
exit 2 means the review is unavailable. The report separately records whether
the effective direct target and scope match. It does not disclose cell values,
but selected sheet names and addresses may be sensitive: keep reports private.

The scope is an explicit ordinary ASCII defined name (case-insensitive
comparison) in an exact selected worksheet; an internal absolute cell or
ordered rectangular range on one named worksheet. The local worksheet scope
is resolved by actual sheet ordinal to its exact name; unrelated worksheet-local
names are outside the selected scope. The reviewer accepts a simple quoted
sheet name and checks the worksheet relationship and bounds. Missing names,
ambiguity, unsupported relative/dynamic/external definitions or invalid scope
are unavailable, not passes. The XML and archive budgets are inherited from
the scoped XLSX worksheet review (8 MiB file/member, 64 MiB expanded, up to
1,000 members). It reads trusted, quiet local workbooks; it does not protect
against concurrent replacement, calculate formulas, resolve arbitrary external
names/tables/formula contexts, attest a workbook is valid, or compare cell
values, hidden name attributes, comments, layout or other contents. In
particular, name scope precedence is scoped to a simple unqualified selected
binding, not every formula lookup case in Excel. No input is rewritten.

To combine the same declaration check with filter, print and other selected
checks on fixed byte snapshots, see the [combined workbook receipt](XLSX-DECLARATION-RECEIPT.md#named-reference-filter-and-print-scope-in-one-receipt).

## Reproduce with four fictional workbooks

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5
python -B -m examples.xlsx_named_reference_replay
python -B -m unittest discover -s examples -p test_xlsx_named_reference_receipt.py -v
```

The [observed report](xlsx-named-reference-observed.json) includes the
additional actual LibreOffice import/export. With a trusted local
`soffice` installation, optionally run
`python -B -m examples.xlsx_named_reference_replay --with-office`.
The base case and pure receipt tests need no office app. The replay creates
only invented temporary copies and verifies original source bytes remain
unchanged. It is not a general formula engine or a repair command.
