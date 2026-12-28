# XLSX stored formula acceptance independent of caches

[XlsxWriter #1249](https://github.com/jmcnamara/XlsxWriter/issues/1249)
reports that a literal containing `_xlfn.` prevents adding the future
function prefix to `TEXTAFTER`. Actual XlsxWriter 3.3.5 and 3.3.7 both
reproduce this. Seven formula controls also cover nested calls, escaped
quotes, and a formula with another already-qualified call. Four of seven
ordinary formula declarations differ from explicitly qualified expectations
in both versions; writing the exact qualified formulas passes all seven.
All cached values are identical in the deficient and explicit workbooks.
No Excel or formula recalculation was run.

The dependency-free checker compares selected ordinary worksheet XML
formula text to an independently approved literal contract. It does not
parse or rewrite formulas, guess future-function prefixes, or treat
a matching cached value as proof. Shared or array formula attributes are
refused, as are duplicate selected cells or invalid evidence.

```json
{"schema":"batchreceipt.xlsx-formula-declaration.v1","sheet":"Data","cells":[{"cell":"B2","formula":"_xlfn.TEXTAFTER(A2,\"_xlfn.\")"}]}
```

Use the literal stored text **without** the leading equals sign.

```sh
python -S -B -m examples.xlsx_formula_declaration_receipt received.xlsx approved.json --require-plan-sha256 PIN
```

Exit 0 = exact selected declarations; 1 = any missing, nonformula or
different cell; 2 = invalid or unsupported evidence. The report identifies
approved row ordinals without printing formula text. It leaves the
workbook unchanged, only checks a selected small trusted workbook
snapshot, and does not establish Excel execution compatibility or results.

[3.3.5 observed](xlsx-future-formula-335.json) ·
[3.3.7 observed](xlsx-future-formula-337.json) ·
`python -B -m examples.xlsx_future_formula_replay`.
