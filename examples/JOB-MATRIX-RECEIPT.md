# CI matrix receipt

A green job can have skipped a necessary integration; five passing jobs
do not prove a six-job matrix passed. This local example checks a named
matrix **and required step names** against an independent contract before
treating a CI batch as ready. It does not contact GitHub, rerun a job,
or infer test execution from a green step.

Create a contract using the matrix and step names approved before
running the workflow, for example:

```json
{
  "run_id": 123456,
  "jobs": {
    "test (ubuntu-latest, 3.12)": ["Run python -m unittest -v", "Run examples with required integration receipts"],
    "test (macos-latest, 3.10)": ["Run python -m unittest -v", "Run examples without optional integrations"]
  }
}
```

Use the actual run ID and all expected job names for your workflow.
Supply a local JSON object with a `jobs` array: job records need ID,
run ID, exact job name, status, conclusion and, for required steps,
a steps array with names/statuses/conclusions. The job names must
match exactly once; extra jobs also require review. If the source
provides `total_count`, a mismatch is an invalid input. The caller
must collect all pages from **one selected attempt** and verify the
commit separately; this checker does not establish those facts.
See [GitHub's job listing documentation](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt).

```sh
python examples/job_matrix_receipt.py contract.json jobs.json
```

Exit 0 means the supplied matrix and named steps all report completed
success; exit 1 means a mismatch; exit 2 means invalid/unreadable input.
A passing step is evidence of recorded CI status, not proof of test
coverage or executed assertions. Pair with the
[required-test receipt](REQUIRED-TEST-RECEIPT.md) when relevant.

## Actual run replay

[BatchReceipt run 51713913629](https://github.com/aevumworks/batchreceipt/actions/runs/51713913629)
reported five successful Linux/Windows/macOS jobs and one cancelled
macOS Python 3.10 job. The independent contract was the six matrix
combinations in that commit's workflow, each requiring the actual
core, applicable examples and installed-console smoke step.
Using the observed job/step records on December 25, 2026,
the checker returned exit 1: five jobs and all their 15 required steps
passed, and the cancelled job lacked all three required steps.
The synthetic tests include a fully completed control, a skipped
integration in a green job, ambiguous names, a missing step,
a cancelled/missing matrix member, truncated records and foreign run IDs.

A second observed positive control was
[PackReceipt run 51714262146](https://github.com/aevumworks/packreceipt/actions/runs/51714262146).
Its independent three-job contract came from
[that commit's workflow](https://github.com/aevumworks/packreceipt/blob/55ed4aeb0e7ff6d57d470d80cf9310cf864c186e/.github/workflows/test.yml),
requiring unittest discovery, installation, pip check and installed smoke
on each matrix member. All three jobs and 12 named steps passed;
the receipt returned exit 0. On local copies of those observed records,
27 intentional one-at-a-time mutations (three omitted jobs, 12 removed
required steps and 12 changed-to-skipped required steps with job
conclusions left green) were all rejected. These mutations are controls,
not defects in PackReceipt or GitHub Actions.

## A real single-job retry: completed matrix is not a fresh full rerun

On [BatchReceipt run 51718097872, attempt 1](https://github.com/aevumworks/batchreceipt/actions/runs/51718097872/attempts/1)
(commit `b0b7a6697e9c2c47d6963afe200b51570333b2dd`), five jobs
successfully executed the six new matrix tests. The remaining
macOS Python 3.10 job
[was not acquired by a hosted runner](https://github.com/aevumworks/batchreceipt/actions/runs/51718097872/job/159877904276);
it was cancelled before the tests, not an assertion failure.

We retried just that job. The same run's
[attempt 2](https://github.com/aevumworks/batchreceipt/actions/runs/51718097872/attempts/2)
finished successfully. The new macOS 3.10 job
[159885612279](https://github.com/aevumworks/batchreceipt/actions/runs/51718097872/job/159885612279)
actually executed all six new matrix tests (and reported 126 example
tests, with optional skips). The other five job records had new IDs,
yet their complete decoded log text matched exactly
the corresponding earlier logs, including the original timestamps.
For instance Ubuntu 3.10 changed from job 159877904447 to 159885613589.
The observed effective matrix passed all six jobs and 18 required
steps; this checker returned exit 0 on the collected attempt-2 job
records. It was **not six fresh executions**.

A selected attempt's returned jobs can include inherited results.
Treat this check as acceptance of the reported effective matrix,
not proof of new execution. Do not merge job records across commits
or assume a new job ID proves a test ran again. GitHub describes
[how excluded jobs retain their outputs](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs).
This example has no automatic retry, cross-attempt aggregation,
log provenance verification, or assertion-coverage inference.
