# Identical workbook values can conceal different edit declarations

A deliverable spreadsheet may preserve all data, the formula expression
and cached result while losing the intended edit workflow. This scope
compares the explicitly selected, **password-free** worksheet protection
declaration and direct/base cell style protection declarations for ordinary
stored cells. It does not inspect passwords, test editing restrictions,
decrypt a workbook, or claim spreadsheet protection is a security boundary.

The actual XlsxWriter 3.3.5, openpyxl 3.1.5 and pandas 2.2.3 replay creates
five fictional Report workbooks. The read-back DataFrames all contain
Input=20 and Total=40, and the B2 formula remains `=A2*2`.
One reference has sheet protection declared, editable A2, and B2's
hidden formula style. The independent native reader confirms the selected
declaration variations.

| Candidate | Sheet declaration | Selected cell style | Exit |
| --- | --- | --- | --- |
| Same | match | match | 0 |
| Sheet protection absent | different | match | 1 |
| Input cell lock changed | match | A2 different | 1 |
| Formula hidden declaration changed | match | B2 different | 1 |
| Locked-cell selection policy changed | different | match | 1 |

The check identifies literal selected Boolean declarations (normalizes
0/1 and false/true spellings while keeping omission distinct). It does
not claim to resolve effective style inheritance, application behavior,
workbook-level or protected-range policy, or confidentiality. Credential-
bearing or unsupported sheet-protection attributes are refused, without
returning their values. The independently tested composition with print
scope retains a separate print difference even when edit policy is
unavailable.

## Run without an Office installation

```sh
python -S -B -m examples.xlsx_protection_receipt approved.xlsx delivered.xlsx --sheet Report --cell A2 --cell B2 --require-approved-sha256 HEX
```

Use independently retained SHA-256 of the exact approved source workbook.
Both input byte snapshots are bounded and read-only. Exit 0 matches the
selected declarations, 1 differs, 2 is unsupported/unavailable.
The [combined declaration command](XLSX-DECLARATION-RECEIPT.md#explicit-password-free-worksheet-edit-policy-and-print-declarations)
supports edit policy and print scope with `--policy-cell`.
Use small trusted settled local workbooks and retain only the results
needed for your workflow.

For the actual synthetic native test:
`python -B -m unittest examples.test_xlsx_protection_receipt -v`
with the three library versions above.
