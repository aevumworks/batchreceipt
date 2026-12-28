# Equal spreadsheet values do not prove equal report number formats

A report can preserve stored numbers while changing the percentage,
scale or visibility declaration that a recipient relies on. The
[Microsoft number format guide](https://support.microsoft.com/en-us/excel/number-format-codes-in-excel)
explains percent and scaling markers; the check here compares exact
stored declarations, not a rendering engine.

Use independently approved workbook bytes and explicit cell addresses:

```sh
python -S -B -m examples.xlsx_number_format_receipt approved.xlsx delivered.xlsx --sheet Report --cell B2 --cell B3 --cell B4 --require-approved-sha256 APPROVED_SHA256
```

The dependency-free reader compares the selected literal numeric cell's
direct cell XF and referenced base-style number-format declarations,
plus the explicit applyNumberFormat flag. Custom IDs resolve to their
literal format codes, so changing only the custom numeric ID and its
references passes. Built-in codes are compared by declared ID, not
locale-dependent appearance. It uses the same bounded fixed snapshot
and selected worksheet relationship checks as the other declaration
receipts. It reports changed cells/fields and snapshot hashes, not
source values or workbook contents. Exit 0 matches, 1 differs, 2
unavailable. Formula/text/absent cells, conflicting style definitions
and ambiguous packages are not accepted.

## Actual native spreadsheet replay

XlsxWriter 3.3.5 writes a fictional rate (0.125), amount (123456), and
count (17). Four disposable variants modify only `xl/styles.xml`.
The original and every candidate have byte-identical full worksheet
XML and all the other ZIP members. Native pandas 2.2.3 reads equal
DataFrames; independent openpyxl 3.1.5 reads these number formats:

| Variant | Changed declaration | Receipt |
| --- | --- | --- |
| Control | none | match |
| Rate | 0.000% → 0.000 | B2 differs |
| Amount | #,##0.00, → #,##0.00 | B3 differs |
| Count | 0.0000 → ;;; | B4 differs |
| Custom format ID renumber only | identical resolved code | match |

This establishes a declaration-loss mode, not a viewer bug: no Excel UI,
LibreOffice renderer or display text was captured. The selected
literal format may affect units/visibility in a conforming renderer;
compare actual rendered output separately when needed. The tool does
not compare numeric cell values, formula caches, conditional formats,
other style properties, merged cells, locale details or workbook-wide
rendering; use the separate relevant receipts. All fixtures are invented,
and source bytes remain unchanged during verification.

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5 pandas==2.2.3
python -B -m unittest discover -s examples -p test_xlsx_number_format_receipt.py -v
```

## Include number formats in the same report-approval receipt

The [combined declaration review](XLSX-DECLARATION-RECEIPT.md) can
compare print scope and the selected numeric format declarations on
the same immutable local copies:

```sh
python -S -B -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx --sheet Report --check number-format --format-cell B2 --check print-scope --require-approved-sha256 APPROVED_SHA256
```

The native combined replay holds all DataFrame values equal. Control
matches both, a format-only change fails only the number-format check,
a print-only change fails only print scope, and the combined change
fails both. Selecting a text cell makes the number-format check
unavailable, while the detected print difference is still reported.
