# Equal XLSX data does not establish equal conditional warnings

A recipient who scans a report for red exceptions can depend on formatting
logic, not just its data. Microsoft's
[conditional-formatting guidance](https://support.microsoft.com/en-gb/excel/use-conditional-formatting-to-highlight-information-in-excel)
describes composition of nonconflicting rules and Stop If True.
[SpreadsheetML priority](https://learn.microsoft.com/en-us/office/open-xml/spreadsheet/working-with-conditional-formatting)
is distinct from physical XML element order.

## Replay

```sh
python -m pip install XlsxWriter==3.3.5 openpyxl==3.1.5 pandas==2.2.3
python -m unittest -v examples.test_xlsx_conditional_rule_replay
```

The test writes one fictional workbook (values −1, 6, 10). It creates
three variants by changing only the sheet's conditional-formatting XML
block. Every other part, including styles.xml, is byte-identical;
the DataFrames are identical on native pandas read-back. An independent
openpyxl parser reads the ranges, numeric priorities, predicate, thresholds,
stop flag and referenced differential font/fill. The test does not
modify any existing workbook.

| Actual workbook | Rule 1 (>5, amber fill) | Rule 2 (>7, red font) | Predicted cue for 10 under documented composition |
| --- | --- | --- | --- |
| Approved | priority 1, no stop | priority 2, no stop | red on amber |
| Stop flag only | priority 1, stop | priority 2, no stop | black on amber |
| Reverse physical XML order only | priority 1, no stop | priority 2, no stop | red on amber |
| Swap numeric priorities in stop variant | priority 2, stop | priority 1, no stop | red on amber |

The first two rule columns are verified **declarations**, not rendered
pixels. The last column is a prediction based on documented semantics
for this narrowly chosen pair of ordinary greater-than rules, not a
rendering result. The separate actual Calc export below demonstrates
why these must be kept distinct.

Use an explicitly approved ruleset and resolved differential styles when
checking a report that depends on warning colors. Compare actual observed
rendering separately if visual acceptance matters. Formula, extension,
icon-set and other rule types are outside this experiment. The combined receipt now offers an explicit, independently pinned
`conditional-rule` check for the supported scope below.

## Review delivered warning declarations

The fixed-snapshot combined receipt compares ordinary literal-threshold
`cellIs` numeric comparisons (including two ordered bounds for
`between` / `notBetween`), ranges, priority, Stop If True, and resolved
RGB differential font/solid-background declarations on one selected sheet.
Physical rule order and differential-style table ID changes alone do not
change the receipt. Missing rules or altered supported declarations differ.
Other rule types, formula thresholds, unsupported styles and worksheet
extensions are unavailable, not silently accepted. Numeric threshold
spelling is compared conservatively. This checks declarations, not a
renderer or the cell values themselves.

```sh
python -m examples.xlsx_declaration_receipt approved.xlsx delivered.xlsx \
  --sheet Report --check conditional-rule --require-approved-sha256 APPROVED_SHA256
```

For an existing delivery batch, select `conditional-rule` in the pinned
[XLSX batch plan](XLSX-BATCH-REVIEW.md) alongside independent per-job cell
expectations. No producer reruns. In the actual writer test, twelve workbook
variants have identical selected numeric values: 3 declaration matches,
5 changed rule sets, 4 unavailable variants.

```sh
python -m unittest -v examples.test_xlsx_conditional_rule_receipt
```

## Actual Calc PDF export, separately observed

Using LibreOfficeDev 26.8.0.0.alpha0 (2c87e51eeaa2b413ff4ae097b2705eea1995d8e5)
and PyMuPDF 1.26.6, four actual PDF exports from the same controlled
workbook variations yielded these extracted font and background declarations
at the value 10. An independent static red-font and amber-fill control
was present in every exported PDF. All four native pandas DataFrames match.

| Arm | Observed text color | Observed amber background |
| --- | --- | --- |
| Baseline | black | yes |
| Stop flag only | black | yes |
| Physical order only | black | yes |
| Swapped numeric priority | red | no |

In this specific development build, the baseline and stop variant render
the same observed cue despite their different declarations; changing
numeric priority changes the observed cue. This is not an Excel result
or a claim about all LibreOffice releases. The declaration receipt is
therefore intentionally not replaced by a visual comparison.

Optional local replay, using installed Calc and the dependencies above
plus PyMuPDF 1.26.6:

```sh
python -m examples.xlsx_conditional_render_replay
```

[Recorded renderer observation](xlsx-conditional-render-observed.json).
The script reports the actual local version and result; it does not
require other versions to reproduce the same rendering. No user files
are edited.

## Calibration against a public XlsxWriter example

The [upstream XlsxWriter 3.3.5 conditional-format example](https://github.com/jmcnamara/XlsxWriter/blob/2150df837dd62a619ee24eb6555a457a2f974243/examples/conditional_format.py)
creates nine sheets with real writer-supported warning declarations.
After writing with XlsxWriter 3.3.5 and reading/resaving with openpyxl 3.1.5,
all nine pandas 2.2.3 DataFrames remain equal. The constrained receipt now
qualifies three sheets: ordinary comparisons (Sheet1), two-bound intervals
(Sheet2), and noncontiguous ranges (Sheet6). The other six are explicitly
unavailable, even when self-compared. We do not claim general formatting
coverage. The independent XML read of the data-bar sheet sees four x14
extension rule declarations before the openpyxl roundtrip and none after;
openpyxl also warns about unsupported extensions. This shows why refusing
unsupported rules rather than comparing just the cells is important.

The downloaded source is pinned before execution; no copy of it is included
in this repository. From the source root:
```sh
curl -fsSL https://raw.githubusercontent.com/jmcnamara/XlsxWriter/2150df837dd62a619ee24eb6555a457a2f974243/examples/conditional_format.py -o public-conditional-format.py
python -B -m examples.xlsx_conditional_public_replay public-conditional-format.py
```
[Recorded native observation](xlsx-conditional-public-observed.json).
The interval check keeps both literal bounds in order; missing, extra
or formula bounds remain unavailable.
