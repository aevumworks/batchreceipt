# One explicit XLSX declaration receipt, not separate commands

When a workbook is a delivered report or editable template, its merged
ranges, input validation rules, print, AutoFilter, selected name and table bindings, and navigation declarations
may be part of the acceptance requirements. Check the required declarations together
instead of inferring them from unchanged cell values.

```sh
python -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx   --sheet Report --check merged-ranges --check validation --check print-scope --check navigation
```

Each check is opt-in. Navigation applies to the entire workbook; the other
checks require an explicit sheet. Navigation alone does not require
`--sheet`. The receipt names unchecked categories. It takes
bounded local byte snapshots (8 MiB per workbook), records the SHA-256 of
each, and evaluates the selected checks on the same two snapshots. This
avoids reading different file versions during the individual checks.
Use trusted, quiet input files. The copies exist only in temporary space;
no source file is rewritten, and no external links or network are opened.
The snapshot hashes identify the bytes reviewed, not their authenticity. An optional
`--require-approved-sha256 HEX` binds the exact approved snapshot to an
independently retained SHA-256; a wrong pin stops the review before the delivered file is read.

| Exit | Meaning |
| ---: | --- |
| 0 | Every selected declaration check matched |
| 1 | At least one selected check differed and none were unavailable |
| 2 | At least one selected check was unavailable, or snapshot/selection failed |

An unavailable check does not suppress a detected difference in another
check. A reference with no explicit validation or print rules is
unavailable for those checks; absent merge declarations are an explicit
empty roster. A selected AutoFilter check requires an explicit reference
filter, and supports ordinary stored value lists only. Invalid check selection
or an unavailable snapshot exits 2 with a short diagnostic; per-check unavailability retains JSON results.

## Real native replay

The integration test uses openpyxl 3.1.5 and pandas 2.2.3. A fictional sheet
holds three records, total 60, a separate merged range, a whole-number
validation rule, a print area and a repeated print title row. Every
candidate has the identical read-back DataFrame. The real CLI results:

| Approved / candidate | Merged ranges | Validation | Print scope | Navigation | Exit |
| --- | --- | --- | --- | --- | ---: |
| Original / openpyxl round-trip | match | match | match | match | 0 |
| Original / cropped print range | match | match | different | match | 1 |
| Original / pandas data-only export | different | different | different | match | 1 |
| Original / cropped, merge check only | match | not checked | not checked | not checked | 0 |
| Data-only export / original | different | unavailable | unavailable | match | 2 |

A second actual fixture holds a visible Report and Archive. The named
Report DataFrame remains identical when Archive becomes veryHidden or
the Report print area is cropped. The combined receipt keeps the
independent outcomes:

| Candidate | Print scope | Navigation | Exit |
| --- | --- | --- | ---: |
| Very hidden Archive | match | different | 1 |
| Very hidden Archive, cropped print area | different | different | 1 |
| Cropped, ambiguous multiple workbook views | different | unavailable | 2 |

## Filter and print declarations on the very same snapshots

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --check autofilter --check print-scope --normalize-filter-defaults
```

The default AutoFilter policy remains literal. The optional
`--normalize-filter-defaults` switch is accepted only when `autofilter`
is selected; it applies the three [scoped schema defaults](XLSX-FILTER-RECEIPT.md)
and retains the literal match result. It does not change other checks.

An actual openpyxl 3.1.5 / XlsxWriter 3.3.5 experiment uses identical
three-record DataFrames and the same specified print area. Both writers
store equivalent filter default booleans, but their literal print
declarations differ: openpyxl quotes the sheet name and XlsxWriter does
not. Under the independently selected exact print policy, that difference
remains visible; this is not evidence of changed rendered print output.

| Candidate | Normalize filter defaults | Filter | Print | Exit |
| --- | --- | --- | --- | ---: |
| Same workbook | no | match | match | 0 |
| Other writer | no | different | different | 1 |
| Other writer | yes | match | different | 1 |
| Changed ordinary criterion | yes | different | match | 1 |
| Changed criterion and cropped print area | yes | different | different | 1 |
| Unsupported custom filter and cropped print area | yes | unavailable | different | 2 |

Filter-only comparison of the other writer returns 0 and explicitly
lists print scope as unchecked. Both input hashes are retained and the
source files are unchanged. The receipt does not evaluate filter visibility
or normalize print formulas.

## Named reference, filter and print scope in one receipt

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --name ApprovedTotal --check named-reference --check autofilter --check print-scope
```

The name check requires one explicit ordinary ASCII `--name` and the selected
sheet. The option is refused without `named-reference`, and cannot be repeated.
It is never inferred from formulas. The [selected name binding scope](XLSX-NAMED-REFERENCE-RECEIPT.md)
reviews direct absolute local references, resolving local and global names on
the selected worksheet. The receipt records the selected sheet/name and retains
the independent same-effective-target and same-effective-scope fields. As with
other selected checks, all read the fixed byte snapshots identified by the
receipt hashes and leave the sources unchanged. This remains a declaration
comparison, not a calculation engine or a print or filter visibility audit.
Keep receipts containing internal sheet names and addresses private.

Five actual XlsxWriter 3.3.5 workbooks have identical visible cell payloads,
stored formula and cache, and print declarations. The global name points to
the approved Data cell; a local name can override it independently of the
ordinary AutoFilter criterion. The native CLI test uses openpyxl to check
the read-back cells and preserves both original byte hashes.

| Candidate | Named reference | AutoFilter | Print scope | Exit |
| --- | --- | --- | --- | ---: |
| Approved | match | match | match | 0 |
| Local named override only | different | match | match | 1 |
| Filter criterion only | match | different | match | 1 |
| Both changed | different | different | match | 1 |
| Dynamic named reference + changed criterion | unavailable | different | match | 2 |

A missing or unsupported selected name does not erase the detected filter
difference. Old invocations without a name do not activate this new check;
it is now listed among the unchecked categories.

The test also checks exact input hashes after review and rejects duplicate
or empty check selections and oversized files. Native checks are required
in the optional-dependency CI job.

The component scopes remain narrow: [merged ranges](XLSX-MERGE-RECEIPT.md),
[validation declarations](XLSX-VALIDATION-RECEIPT.md),
[print declarations](XLSX-PRINT-SCOPE-RECEIPT.md),
[workbook navigation](XLSX-NAVIGATION-RECEIPT.md), and
[worksheet filters](XLSX-FILTER-RECEIPT.md), and [selected name binding](XLSX-NAMED-REFERENCE-RECEIPT.md). The combined receipt
does not compare cell values, calculate formulas, render printable pages,
evaluate validation rules, or certify a workbook. Add independently
approved data checks separately when data equality is part of the contract.

```sh
python -m pip install pandas==2.2.3 openpyxl==3.1.5 XlsxWriter==3.3.5
python -m unittest discover -s examples -p test_xlsx_declaration_receipt.py -v
```


## Selected Excel table binding alongside name, filter and print declarations

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --check table-binding --table Parts --check named-reference --name ApprovedTotal --check autofilter --check print-scope --require-approved-sha256 "$APPROVED_SHA256"
```

The [table binding receipt](XLSX-TABLE-BINDING-RECEIPT.md) is a separate
explicit selection. Its scope is a locally declared table range, ordered
column-name digest and header/totals row role counts, not calculation of
structured references. An actual XlsxWriter fixture preserves worksheet
cells, the `SUM(Parts[Amount])` formula and saved total 60, including the
third record amount 30. The independent approved workbook still differs
from variants with changed table ref, named reference or separate filter:

| Variant | Table binding | Named reference | Filter | Print | Exit |
| --- | --- | --- | --- | --- | ---: |
| Reference | match | match | match | match | 0 |
| Table shrinks | different | match | match | match | 1 |
| Name changes | match | different | match | match | 1 |
| Filter changes | match | match | different | match | 1 |
| All three change | different | different | different | match | 1 |
| Unsupported table target + other changes | unavailable | different | different | match | 2 |

All four checks operate on identical fixed snapshots. The saved formula
cache is an observation, not recalculated Excel output. A wrong approved
hash returns 2 without reporting a declaration match. The selected table
and name must be supplied explicitly and exactly once for their respective
checks; unselected names or tables are rejected. No raw table column labels
or filter values appear in reports. Source bytes remain unchanged.

## Legacy notes and print scope on the same approved snapshots

```sh
python -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx \
  --sheet Report --check legacy-note --note-range A1:B2 \
  --check print-scope --require-approved-sha256 APPROVED_HASH
```

The optional [legacy note receipt](XLSX-NOTE-RECEIPT.md) needs
openpyxl and an explicit range plus independent approved hash.
The output reports plain text/author/position differences without
disclosing the content, and treats unsupported modern threaded
comments as unavailable. The independently selected print check
still reports its own result from the same file snapshots.

Actual workbook controls: both match (0), only notes lost (1),
only print range changed (1), both changed (1), unsupported
threaded notes with changed print range (2, retaining the detected
print difference). No formula evaluation, rendering or note editing.

### Try real workbook acceptance without your own files

```sh
python -B -m examples.try_xlsx_review
```

Requires openpyxl 3.1.5 and pandas 2.2.3. The trial builds a small
fictional report with two review notes, a whole-number validation
rule, and a print area. Four actual candidate workbooks read back
with identical selected table values: one round-trip copy passes;
one loses a note; one changes the print area; a regular pandas export
loses all three kinds of declarations. The CLI compares the fixed
approved bytes to each candidate and refuses a wrong approval pin.
It tests an explicit contract, not every facet of spreadsheet
presentation. No user data, network or external links. Use
`--json` for the [recorded machine-readable result](observed-xlsx-review-trial.json).

## Check selected numeric format declarations together with print scope

Select `--check number-format` with one or more explicit
`--format-cell B2` arguments (up to 100 distinct cells) and the
independently retained `--require-approved-sha256` digest. This checks
resolved direct/base number-format declarations and explicit apply flags
for stored literal numeric cells, not displayed values or formulas.

The [native number-format replay](XLSX-NUMBER-FORMAT-RECEIPT.md) compares
five same-data report deliveries. Format-only, print-only and combined
changes are independently detected; an unsupported selected text
cell leaves the other print difference visible with exit 2.

## Chart binding and print scope on the same approved bytes

```sh
python -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --require-approved-sha256 HEX --check chart-binding --check print-scope
```

The [chart binding check](XLSX-CHART-BINDING-RECEIPT.md) requires an independently retained approved SHA-256. It compares one ordinary bar/line chart's selected local category/value references and series order; a missing attached chart is different, whereas multiple charts or unsupported references are unavailable. Other explicitly selected checks keep their independent outcomes.

Six native XlsxWriter candidates share byte-identical worksheet cell data and use two independently varied declarations:

| Candidate | Chart binding | Print scope | Exit |
| --- | --- | --- | ---: |
| Identical | match | match | 0 |
| Changed chart source | different | match | 1 |
| Cropped print range | match | different | 1 |
| Both changed | different | different | 1 |
| Ambiguous chart roster, cropped print | unavailable | different | 2 |
| Missing chart, cropped print | different | different | 1 |

Both snapshot digests are checked, and source files remain unchanged. This is not chart rendering, evaluation of caches, or print visibility verification.

### Try the four-check native workbook workflow

```sh
python -B -m examples.try_xlsx_review --with-chart
```

The optional chart trial adds Region data to the approved fictional report and an attached chart referencing ID. The chart-only edit rebinds its category reference to Region; the selected table's values remain identical. The native pandas data-only export independently drops all four selected declarations (chart binding, validation, legacy notes, print scope). The wrong approved digest is refused and inputs remain unchanged.

The [machine-readable five-candidate result](observed-xlsx-chart-review-trial.json) retains each independent check. The default three-check trial is unchanged. The trial's own acceptance guards remain active under Python `-O`; it fails rather than reporting a successful receipt if any expected result differs. The fixture files are generated in temporary space, not user workbooks.


## Explicit password-free worksheet edit-policy and print declarations

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --check edit-policy --policy-cell A2 --policy-cell B2 --check print-scope --require-approved-sha256 HEX
```

The [selected edit-policy receipt](XLSX-EDIT-POLICY-RECEIPT.md) compares
the sheet policy and direct/base cell style declarations on the same fixed
snapshots. It requires an independent approved digest and explicit cells.
Unsupported credential-bearing declarations make only this check
unavailable (JSON retains any separate print differences). This is not
a password, encryption or edit-enforcement audit.

The workbook-level `calculation-policy` check needs no selected sheet
when used alone, but requires independently retained approved bytes.
See [the actual calculation policy replay](XLSX-CALCULATION-POLICY-RECEIPT.md).

## Chart display declarations

Select `--check chart-display` with `--require-approved-sha256` and a sheet to compare literal visible-only and blank handling in addition to chart binding. See [native chart display replay](XLSX-CHART-DISPLAY-RECEIPT.md).
