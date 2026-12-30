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

## Conditional number-format sections: raw serial, role and imported type

The [Microsoft custom format guide](https://support.microsoft.com/en-us/excel/review-guidelines-for-customizing-a-number-format)
describes bracket comparisons and elapsed-hour formatting. Two disjoint
clauses can be reordered without changing the *selected role* for
nonnegative values. This is a custom number-format declaration, not
worksheet Conditional Formatting.

We wrote a fictional workbook with serials 0, 0.5, 0.75, 1, 1.25, 2.5
and an elapsed-duration section for values at least one day. The two
alternatives changed only the one custom format value in the styles XML;
all other archive members, including the worksheet, were byte-identical.

| Explicit custom format | openpyxl 3.1.5 selected column | python-calamine 0.6.1 selected column |
|---|---|---|
| `[>=1][h]:mm;[<1]0.00` | six timedeltas | six floats |
| `[<1]0.00;[>=1][h]:mm` | six numbers | six floats |
| `[>=1]h:mm;[<1]0.00` | three time, three datetime | six floats |

Plain numeric and plain elapsed-hour columns were independent controls:
all six numeric values and six timedelta durations agreed in both actual
readers. Thus neither reader's parsed type alone establishes which section
the conditional format chooses for each cell. Import behavior is a
different contract from a spreadsheet renderer, not necessarily a defect.

For the first two format strings the independently computed selected roles
are numeric for the first three values and elapsed for the final three.
Their intended dot-decimal display targets are 0.00, 0.50, 0.75,
24:00, 30:00, 60:00; no Excel or Calc rendering was performed here.
The clock control changes the latter three declared roles. In particular
the intended 30:00 elapsed display becomes a 6:00 clock display.

Use the read-only receiver with independently pinned original bytes:

```sh
python -S -B -m examples.xlsx_conditional_format_role approved.xlsx received.xlsx --sheet Report --cell A1 --cell A2 --require-approved-sha256 APPROVED_DIGEST
```

This compares the exact raw serial and selected role, and independently
reports literal declaration equality. The equivalent reordered clauses
match the first two checks despite all six literal declarations differing.
The clock control fails three role checks with all raw serials equal.
Scope is intentionally limited: four exact format codes, numeric literal
nonnegative quarter-day serials up to 366, direct custom declarations
with ordinary zero base style, specified selected coordinates. Other
formats or inheritance are unavailable, not heuristically accepted.
Exit 0 = serial and declared role equality, 1 = difference, 2 = unavailable.
The report explicitly states rendering is not verified. No file edits.

```sh
python -m pip install openpyxl==3.1.5 XlsxWriter==3.3.5 python-calamine==0.6.1
python -B -m unittest examples.test_xlsx_conditional_format_role -v
```
