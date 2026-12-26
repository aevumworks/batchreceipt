# One explicit XLSX declaration receipt, not separate commands

When a workbook is a delivered report or editable template, its merged
ranges, input validation rules, print and navigation declarations may be part of
the acceptance requirements. Check the required declarations together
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
The snapshot hashes identify the bytes reviewed, not their authenticity.

| Exit | Meaning |
| ---: | --- |
| 0 | Every selected declaration check matched |
| 1 | At least one selected check differed and none were unavailable |
| 2 | At least one selected check was unavailable, or snapshot/selection failed |

An unavailable check does not suppress a detected difference in another
check. A reference with no explicit validation or print rules is
unavailable for those checks; absent merge declarations are an explicit
empty roster. Invalid check selection or an unavailable snapshot exits
2 with a short diagnostic; per-check unavailability retains JSON results.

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

The test also checks exact input hashes after review and rejects duplicate
or empty check selections and oversized files. Native checks are required
in the optional-dependency CI job.

The component scopes remain narrow: [merged ranges](XLSX-MERGE-RECEIPT.md),
[validation declarations](XLSX-VALIDATION-RECEIPT.md),
[print declarations](XLSX-PRINT-SCOPE-RECEIPT.md), and
[workbook navigation](XLSX-NAVIGATION-RECEIPT.md). The combined receipt
does not compare cell values, calculate formulas, render printable pages,
evaluate validation rules, or certify a workbook. Add independently
approved data checks separately when data equality is part of the contract.

```sh
python -m pip install pandas==2.2.3 openpyxl==3.1.5
python -m unittest discover -s examples -p test_xlsx_declaration_receipt.py -v
```
