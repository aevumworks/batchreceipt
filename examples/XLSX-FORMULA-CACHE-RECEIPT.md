# A stored formula is not a stored result

For spreadsheet consumers that read cached cell values without
recalculating the workbook, a correct formula alone does not establish
the expected delivered result. XlsxWriter documents its
[default formula cache behavior](https://xlsxwriter.readthedocs.io/working_with_formulas.html),
and openpyxl documents [data_only](https://openpyxl.readthedocs.io/en/stable/tutorial.html).

An actual synthetic workbook with A1=2 and A2=3 was generated using
XlsxWriter 3.3.5 and read with openpyxl 3.1.5. The independently intended
ordinary formula at B1 was `=SUM(A1:A2)` and its expected cached integer
was 5. The ZIP worksheet XML was checked independently.

| Output | Formula | Cached value | Acceptance |
| --- | --- | --- | --- |
| Explicit correct cache | matches | 5 | pass |
| Writer default cache | matches | 0 | reject |
| Explicit stale cache | matches | 9 | reject |
| Correct cached workbook resaved with an unrelated edit by openpyxl | matches | absent | reject |
| Different formula with correct cache | differs | 5 | reject |

These are synthetic, independently specified controls, not a native
Excel recalculation experiment or a bug report against either library.
A workbook intended to recalculate on opening may legitimately omit
the cache; only use this receipt where a stored result is required.

Save an independent expected contract, for example:

    [{"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5}]

Then run:

    python examples/xlsx_formula_cache_receipt.py delivered.xlsx expected.json

The local read-only checker uses openpyxl's two modes separately; it
never calculates formulas, opens external links, launches Excel, or
writes workbooks. It requires both the ordinary formula string and
stored numeric value to match. Its deliberately limited contract is
1–128 unique cells, rows up to 10,000, and integer expected values
within the exact binary64 safe-integer range. Dates, text, Boolean
values, array formulas and formula equivalence are not supported;
an observed equal numeric integer or float is accepted. Status fields
distinguish absent cache, unsupported type, different value and
different formula. No actual formula strings or cache values are
printed; sheet names and cell addresses may be sensitive. A match
does not establish that the stored value was calculated correctly
or independently approved. Exit 0 matches, 1 differs, 2 is unavailable.

    python -m unittest discover -s examples -p test_xlsx_formula_cache_receipt.py -v

## Include explicitly declared literal input cells

A formula and its approved cached result could both remain unchanged
even when an input cell was altered. To bind the scope to selected
numeric inputs as well, declare them explicitly:

    [{"kind":"literal","sheet":"Data","cell":"A1","value":2},
     {"kind":"literal","sheet":"Data","cell":"A2","value":3},
     {"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5}]

The new literal contract requires an actual stored numeric integer
value, not a formula with the same cached result. Existing formula-only
contracts are unchanged. The actual XlsxWriter replay also built a
candidate with A1=20 but B1 still holding the old cache 5, and another
candidate with A1 stored as a formula whose cached result was 2.
Both pass a B1-only check; both are rejected when literal A1 and A2
are explicitly required. The correct three-cell control passes.
This does not infer a formula's dependencies, evaluate the workbook,
or establish that the declared inputs are a complete calculation scope.

## Verify report production and the subsequent folder transfer separately

The [PackReceipt](https://github.com/aevumworks/packreceipt) folder
receipt answers a different question. A byte-identical delivery can
still contain a stale spreadsheet; a valid spreadsheet can arrive
without its required companion file.

    python examples/xlsx_two_stage_handoff.py --packreceipt-root /path/to/packreceipt

The actual local replay used XlsxWriter 3.3.5, openpyxl 3.1.5 and
PackReceipt source commit
`a1fcd5ead6e248a9a251cf26dbe655f905bd4134`.
The invented two-file delivery contains report.xlsx and guide.txt.
The spreadsheet's independent three-cell contract is the one above.
All four locally generated ZIP archives pass their own CRC checks.

| Scenario | Producer cell check | Received cell check | Exact folder receipt |
| --- | --- | --- | --- |
| Correct report and guide | pass | pass | pass |
| Stale input before sender snapshot | reject | reject | pass |
| Guide omitted during transfer | pass | pass | rejects one removed file |
| Report replaced during transfer | pass | reject | rejects one modified file |

The stale-before-snapshot row is a deliberate negative control:
do not create an approved handoff receipt when the production checks
fail. Verify required paths and the intended workbook values first,
then freeze the sender's receipt and verify the received folder
against that receipt. An archive CRC or the byte manifest alone cannot
establish the approved workbook results. Conversely, checking cells
alone cannot establish delivery of a companion file. These are
synthetic tests with real tools, not customer data, legal audit,
Excel recalculation, or a universal semantic correctness guarantee.

## A literal text cell is not an ordinary formula or error cell

Add an independent `literal-text` contract to the same expected-cell
array, alongside ordinary formulas and integer literal inputs:

```json
{"kind":"literal-text","sheet":"Data","cell":"A1","value":"=1+1"}
```

This requires a stored literal string with exact spelling, not a formula
or typed error that happens to expose the same characters. Nonempty
strings up to 32,767 characters are supported. The report identifies
sheet, cell and status, not source text.

Actual openpyxl 3.1.5, XlsxWriter 3.3.5 and pandas 2.2.3 test a four-cell
fictional roster: harmless string `=1+1`, literal `#N/A`, `001` and `中文`.
All writer variants return identical characters when loaded with
openpyxl formula-mode reading, but their stored cell kinds differ:

| Writer path | Matched literal text cells |
| --- | ---: |
| openpyxl ordinary assignment | 2/4 |
| XlsxWriter generic write | 3/4 |
| pandas ordinary XlsxWriter export | 3/4 |
| openpyxl explicit string cell kind | 4/4 |
| XlsxWriter write_string | 4/4 |
| pandas XlsxWriter export with strings_to_formulas disabled | 4/4 |

Changed and missing literal strings also differ. No formula was
evaluated and no workbook was opened in Excel; this checks only the
specified cells in a trusted local workbook. These observations do
not imply the entire workbook is safe or that every formula-like
string behaves the same across spreadsheet applications.

```sh
python -m unittest examples.test_xlsx_literal_text_formula_receipt -v
```
