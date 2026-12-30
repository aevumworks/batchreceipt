# Review a batch of existing report workbooks

Use one independently approved workbook template for the common
edit/print declarations and an explicit per-job cell contract for values
that differ across jobs. This configurable receiver tool combines
literal/formula/cache checks with selected password-free edit and print
declarations, including optional supported conditional-warning rules, on the same fixed workbook snapshot. It never runs a
producer, calculates formulas, edits files or authorizes retries.

Create a plan like this (replace the template hash and the intended
values with independently approved facts):

```json
{
  "schema": "batchreceipt.xlsx-batch-review.v1",
  "template_sha256": "REPLACE_WITH_APPROVED_TEMPLATE_SHA256",
  "sheet": "Report",
  "policy_cells": ["A2", "B2"],
  "checks": ["edit-policy", "print-scope"],
  "jobs": [
    {
      "id": "report-01",
      "file": "report-01.xlsx",
      "cells": [
        {"kind": "literal", "sheet": "Report", "cell": "A2", "value": 20},
        {"sheet": "Report", "cell": "B2", "formula": "=A2*2", "value": 40}
      ]
    },
    {
      "id": "report-02",
      "file": "report-02.xlsx",
      "cells": [
        {"kind": "literal", "sheet": "Report", "cell": "A2", "value": 21},
        {"sheet": "Report", "cell": "B2", "formula": "=A2*2", "value": 42}
      ]
    }
  ]
}
```

Save as `plan.json` and retain its SHA-256 independently of the receiver.
Install openpyxl for the cell reader, then run from the source checkout:

```sh
python -B -m examples.xlsx_batch_review --template approved.xlsx --stage received --plan plan.json --require-plan-sha256 APPROVED_PLAN_SHA256
```

Each row records the stable job ID, filename, actual snapshot digest if
available and independent check states, not formula strings or cached
values. A missing or empty file is a failed inventory; unreadable or
unsupported evidence remains unavailable rather than a silently accepted
or partial result. Exit 0 all selected jobs match, 1 at least one differs
and none unavailable, 2 unavailable or invalid plan.

The native replay uses eight fictional slots: good and a separately
approved different-input report pass; stale cache, edit policy loss
and combined errors fail; malformed, empty and missing are separately
classified. Both ordinary and optimized Python exercise the CLI.
An aliasing filename or wrong plan SHA is refused. No producer executed.

The current scope is one approved template and sheet, 128 jobs, up to
128 selected cell facts per job, distinct portable single-level .xlsx
filenames only, 8 MiB per snapshot / 128 MiB total candidate bytes.
The tool requires ordinary trusted, settled local workbooks; no
arbitrary files on other paths, no symlink/reparse traversal within
the stage, no security or password enforcement assessment. Do not
treat stored cache equality as proof of a recalculation. If not selecting `edit-policy`, set `policy_cells` to an empty list.
`conditional-rule` selects the supported literal numeric RGB declaration
checks described in [conditional rule replay](XLSX-CONDITIONAL-RULE-REPLAY.md).
`calculation-policy` selects the explicit workbook-level calculation settings
from the pinned template, independent of formula/cache values. See
[calculation policy replay](XLSX-CALCULATION-POLICY-RECEIPT.md).

Use `"validation"` in `checks` (or `--check validation` in the CSV
compiler) to require exact ordinary validation declarations from the
approved sheet. The template must contain supported validation rules;
if not, the check is unavailable. This checks stored rules, ranges,
and order, not whether Excel actually enforces them. See
[validation receipt](XLSX-VALIDATION-RECEIPT.md). A native five-workbook
batch preserves the identical selected input, formula and cached
output in every candidate: only the unchanged rule set passes.
Missing rules, shortened ranges, changed numeric limits and changed
list choices are rejected independently of the cell-value check.


```sh
python -B -m unittest examples.test_xlsx_batch_review -v
```

## Try without creating your own files

Download and extract the development source, install the workbook reader
`python -m pip install openpyxl==3.1.5`, then from the source root:

```sh
python -B -m examples.try_xlsx_batch
```

The included [original fictional inputs](xlsx-batch-demo/) are exact-hash
checked. The trial uses the actual CSV compiler and receiver on temporary
copies (no workbook writer needed): complete exit 0; changed B report
exit 1 despite a present file, with different cell and edit-policy
receipts; missing B exit 1 and no semantic check. Look for
`demo_ok: true`. The [observed JSON](observed-xlsx-batch-demo.json)
is also available with `--json`. To regenerate these original fixtures
in a different directory, use XlsxWriter 3.3.5 and
`python -B -m examples.generate_xlsx_batch_demo new-fixtures`.
Same-environment Linux regeneration produced byte-identical assets.
All source fixtures are fictional and read-only.

## Compile the review plan from a cell-intent CSV (no workbook dependencies)

For many distinct reports, author the expected facts in a CSV with the
exact six-column header:

```csv
id,file,cell,kind,value,formula
report-01,report-01.xlsx,A2,literal,20,
report-01,report-01.xlsx,B2,formula,40,=A2*2
report-01,report-01.xlsx,C2,literal-text,001,
report-02,report-02.xlsx,A2,literal,21,
report-02,report-02.xlsx,B2,formula,42,=A2*2
report-02,report-02.xlsx,C2,literal-text,"中文,注释",
```

The shared sheet, template SHA-256 and selected declaration cells are
explicit compilation parameters. Pin the independently approved CSV
bytes before compilation, use a new output filename:

```sh
python -S -B -m examples.xlsx_batch_plan_from_csv approved-cells.csv --require-csv-sha256 APPROVED_CSV_SHA256 --template-sha256 APPROVED_TEMPLATE_SHA256 --sheet Report --check edit-policy --policy-cell A2 --policy-cell B2 --check print-scope --output plan.json
```

This prints the exact compiled plan digest for the receiver command
above. The compiler does not read the template or any delivered file;
it does not invent expected values or recalculate formulas. A UTF-8
BOM is supported, CSV quoting preserves literal text, numeric contracts
require exact signed safe integers, and every cell kind is explicit.
Duplicate cells, aliased filenames, inconsistent job filenames,
unsafe/invalid paths, invalid coordinates and unsupported cell kinds
are refused. The compiler will not overwrite an existing output.

In the native test two approved reports with different numeric results,
leading-zero and quoted Chinese literal text are compiled with Python
site packages disabled and optimization enabled. The real workbook
batch receiver returns 0 for both correct files and 1 after changing
the second report's values. The earlier eight-slot test separately
covers exit 2. Compilation is dependency-free; the receiver uses
openpyxl for the stored cell values.

```sh
python -B -m unittest examples.test_xlsx_batch_plan_from_csv -v
```

## Opt in to the effective binding of an ordinary defined name

An unqualified stored formula can still match its approved text and
cache while the sheet's selected name resolves to a different input.
For a per-batch check, add `"effective-name-binding"` to the plan's
`checks` and an explicit `"names": ["Rate"]` list (up to eight unique
ordinary ASCII names, case-insensitive, excluding reserved/built-in
names). The original v1 plan remains unchanged when this check is not
selected. Alternatively compile from the same pinned cell-intent CSV:
add `--check effective-name-binding --name Rate` to the compiler flags.
The name selection is bound into the compiled plan and the existing
pinned template supplies the expected binding in the selected sheet.

This uses the existing [named-reference parser](XLSX-NAMED-REFERENCE-RECEIPT.md)
on the same trusted byte snapshots already used by the batch reviewer.
The new check compares the **effective declaration scope and normalized
direct absolute target**, rather than the entire global/local roster.
A change to a shadowed global binding or an unrelated local sheet
binding is not a mismatch when the selected binding is unchanged.
Changing local to global scope is a mismatch even when the address
is the same. Unsupported or ambiguous declarations remain unavailable;
the existing parser is conservative even about shadowed declarations.
It does not infer arbitrary formulas, hidden-name metadata, current
cell evaluation, protection enforcement or actual recalculation.

In a real XlsxWriter/openpyxl fictional two-delivery trial, all reports
initially match. For the second delivery, a stored `=Rate*2` and cache
`6` still pass both selected cells and calculation policy when
Report-local `Rate` changes from Rates!A1 to Rates!A2. The optional
effective-name-binding check detects the changed target. The native
reader independently observes the local destination and unchanged
stored formula/cache; no recalculation result is claimed.

| Second delivery | Cells | Effective-name-binding |
| --- | --- | --- |
| Same | match | match |
| Changed selected local target | match | different |
| Changed shadowed global | match | match |
| Added other-sheet local override | match | match |
| Reordered sheets with correct local scope | match | match |
| Local-to-global with same target | match | different |
| Changed target and cache | different | different |
| Changed formula only | different | match |
| Unsupported dynamic local name | match | unavailable |

The existing [resubmission receipt](XLSX-RESUBMISSION-RECEIPT.md)
classifies the changed effective binding as regressed; reordered
but otherwise passing workbooks remain changed-but-matching and
require review of the new bytes. The optional check never authorizes
overwrite, rerun or cleanup, and no selected cell values, formula
text, name strings or target addresses are added to the batch report.

### Reader-only two-delivery name-binding trial

From the complete development source, install only the receiver:

```sh
python -m pip install openpyxl==3.1.5
python -B -m examples.try_xlsx_name_resubmission
```

The included fictional approved workbook was created with XlsxWriter 3.3.5;
the three negative/control workbooks each change exactly one ZIP member.
The CSV pins two expected report formulas and their saved results.
The initial delivery has an incorrect saved value in report B. Each second
delivery repairs B while report A is unchanged, points its local Rate at A2
instead of A1, or changes only the shadowed global name.
The reader independently verifies the stored formula and value and both
name destinations. All three second deliveries pass the legacy cell and
calculation-policy checks; only the wrong local binding fails the explicit
binding gate. Reconciliation distinguishes the unchanged accepted report,
regressed report, and changed-but-still-matching report respectively.

This measures selected declarations and saved values, never Excel
recalculation, formula dependency discovery, or permission to retry. The demo
copies pinned original inputs to temporary staging directories and verifies
unchanged bytes. No workbook writer, producer, Office, account, or API needed.
See [observed results](observed-xlsx-name-resubmission-demo.json).
