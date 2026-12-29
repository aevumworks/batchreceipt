# An unchanged formula and cached result do not establish calculation policy

A report workbook can have byte-identical worksheet XML, including its
formula and saved value, while the workbook's calculation declarations
change. This is a workbook-level declaration, separate from formula
correctness or cache freshness.

## Native offline replay

Actual XlsxWriter 3.3.5 writes three fictional workbooks using its
`set_calc_mode` options. All contain the same `A1=3`, `B1=A1*2` and
explicit cached result 6. Actual openpyxl 3.1.5 reads the same formula
and same cached value in every file. The worksheet XML bytes also match.

| Authored writer mode | Stored selected policy | Stored formula/cache | Exact reference policy |
| --- | --- | --- | --- |
| auto (approved) | fullCalcOnLoad=true, no explicit calcMode | same, 6 | match |
| manual | calcMode=manual, calcOnSave=false | same, 6 | different |
| auto_except_tables | calcMode=autoNoTable, fullCalcOnLoad=true | same, 6 | different |

The two differing cases are intentional writer settings, not a library
defect. No spreadsheet engine is executed: the receipt cannot establish
what Excel/LibreOffice will recalculate, whether the current cache is
fresh, or whether future edits will change the result.

### A real no-edit read/save boundary

The same two libraries also reproduce an unrequested declaration change:
read an XlsxWriter-created workbook with openpyxl and save it to a new
file without editing any cell. Use two literal cells (3 and ID-001) so
formula-cache changes cannot confound the result.

| Original writer mode | After an openpyxl read/save | Receipt |
| --- | --- | --- |
| auto | Selected declaration unchanged | match |
| manual | Adds `fullCalcOnLoad=true` while retaining manual mode and calcOnSave=false | different |
| auto_except_tables | Selected declaration unchanged | match |

All three preserve both cell values, but only two preserve the selected
explicit policy. The difference in manual mode is an observed writer
round trip, not a verdict about Excel's effective calculation behavior.
The independent approval decides whether that explicit change is allowed.

## Inspect a pinned workbook

```sh
python -S -B -m examples.xlsx_calculation_policy_receipt approved.xlsx received.xlsx \
  --require-approved-sha256 INDEPENDENT_APPROVED_SHA256
```

The approved and received files are independently snapshotted, and the
approved bytes must match the separately retained digest. The bounded
read-only checker selects explicit `calcPr` workbook policy:
calculation mode/reference mode, boolean flags, iteration count/delta
and concurrent calculation count. It preserves absence as distinct from
an explicitly stored setting; it does **not** infer defaults. Equivalent
XML boolean spellings and exact decimal delta spellings normalize
without floating-point rounding. Producer calculation-engine ID
(`calcId`) and last-calculation state (`calcCompleted`) are excluded.
Unsupported or malformed declarations and an absent approved policy
produce unavailable, not a guessed match.

Exit 0 means exact selected declarations; 1 means different; 2 means
unavailable. No content changes, formula execution or error recovery
occur.

Use `--check calculation-policy` in the composed workbook declaration
receipt, or include `"calculation-policy"` in the pinned
[batch review plan](XLSX-BATCH-REVIEW.md). Existing per-job cell intent is
still checked independently. In the native three-workbook batch all
selected cells match, but the two different calculation declarations
fail. No producer is invoked or workbook modified.

```sh
python -m unittest examples.test_xlsx_calculation_policy_receipt -v
```

The structural control also verifies delta spelling, excluded engine ID,
missing/duplicate declarations, unsupported values and wrong approval
pins. The native test requires XlsxWriter and openpyxl; no Excel, API or
customer workbook is used.
