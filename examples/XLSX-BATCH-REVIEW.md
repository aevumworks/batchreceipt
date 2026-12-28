# Review a batch of existing report workbooks

Use one independently approved workbook template for the common
edit/print declarations and an explicit per-job cell contract for values
that differ across jobs. This configurable receiver tool combines
literal/formula/cache checks with selected password-free edit and print
declarations on the same fixed workbook snapshot. It never runs a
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
treat stored cache equality as proof of a recalculation. If using only
`print-scope`, set `policy_cells` to an empty list.

```sh
python -B -m unittest examples.test_xlsx_batch_review -v
```
