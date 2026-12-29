# Check the second delivery without losing track of the first

A batch review can pass after a supplier corrects a failed report,
even when another, previously accepted workbook was silently replaced.
The new workbook can still match **all selected** cell and print facts.
That does not establish that previously accepted bytes were preserved.

Use the pinned [batch workbook review](XLSX-BATCH-REVIEW.md) to produce
a prior JSON receipt and a current one using the same independently
approved plan. Freeze the exact first receipt bytes independently,
not a newly edited summary of them. The reconciliation tool confirms
the plan and prior receipt hashes, exact job roster and filenames,
and consistent per-job check states and aggregate outcomes before
classifying each job.

```sh
python -S -B -m examples.xlsx_batch_reconcile \
  --plan plan.json --require-plan-sha256 APPROVED_PLAN_SHA256 \
  --prior prior.json --require-prior-sha256 RETAINED_PRIOR_RECEIPT_SHA256 \
  --current current.json
```

| Classification | Meaning |
| --- | --- |
| unchanged_accepted | Both receipts matched and snapshot digests agree |
| changed_still_matching | Both matched selected facts, but delivered bytes differ; review before accepting |
| recovered | Previously different, now matches selected facts |
| regressed | Previously matched, now different or missing/empty |
| unresolved | Still different |
| now_matching_prior_unavailable | Current matches, but no comparable prior acceptance |
| unavailable | Current evidence is unavailable |

Exit 0 only when the new receipts all match and previously accepted
snapshots are unchanged (or formerly different ones recovered). Exit 1
when any job differs or needs review. Exit 2 for unavailable or invalid
evidence. No producer, workbook edit, automatic retry or external action
is invoked. This is a declaration comparison, not proof of authenticity,
fresh workbook validation, recalculation, or receipt completeness beyond
the retained plan. A differing digest may be caused by harmless metadata;
it does not prove a semantic change. The output is a review list with
snapshot digests, never selected cell values or formula strings.

The native test uses XlsxWriter 3.3.5 and openpyxl 3.1.5 on seven fictional
jobs. It generates actual settled workbooks, performs two real batch
reviews, and checks all seven classifications, including a previously
accepted workbook with a changed unselected document property while all
selected facts still match. It verifies that both directories remain
byte-identical to their pre-review snapshots. The receipt CLI itself
runs without the workbook dependency:

```sh
python -B -m unittest examples.test_xlsx_batch_reconcile -v
python -O -B -m unittest examples.test_xlsx_batch_reconcile -v
```

## One-command trial using included workbooks

From the complete development source, install only the workbook reader
(`python -m pip install openpyxl==3.1.5`) and run:

```sh
python -B -m examples.try_xlsx_resubmission
```

This runs the actual CSV compiler, batch review and reconciliation CLIs
on temporary copies of the four original pinned source fixtures. No
workbook writer, Office, API or account is needed.

| Second delivery | Current receipt exit | Reconciliation exit |
| --- | ---: | ---: |
| B corrected, previously accepted A byte-identical | 0 | 0 |
| B corrected, A document title changed but selected checks match | 0 | 1 |
| B missing, A unchanged | 1 | 1 |
| B corrected, A unreadable | 2 | 2 |

The second case edits only the title in the workbook's core-properties
member. It verifies that all other decompressed ZIP members are identical,
and independently reads the new title using openpyxl. Exit 1 asks for
review of the changed snapshot, not for a rerun and not a claim of
broken cell values. Both the first receipt and all original fixtures
remain unchanged. See [recorded outcomes](observed-xlsx-resubmission-demo.json).

For a more specific reason to review changed bytes, [opt in to selected
effective-name binding](XLSX-BATCH-REVIEW.md#opt-in-to-the-effective-binding-of-an-ordinary-defined-name). A changed input binding can regress even when selected formula text and cache still match.
