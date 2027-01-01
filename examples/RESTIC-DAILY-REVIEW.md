# Review daily backup coverage before trusting a dry-run

[restic #22348](https://github.com/restic/restic/issues/22348)
describes a mixed-timezone day bucket being counted twice.
We downloaded the official Linux amd64 0.20.0 binary and matched its
published release SHA-256
`0ccd9fa7885074a24603b051e01bf9bd8b5e45d6a1791e9d9887e9e9372107f7`.
A **new disposable local repository**, containing one invented text
file, received four timestamped snapshots on three stored local
calendar days. Five actual JSON dry-runs used one group (paths)
with daily quotas 1, 2, 3, 4, and unlimited. No forget execution
without dry-run was performed. The complete native snapshot list
was unchanged before and after all runs.

For quota 3 the native plan retained three snapshots but only two
calendar days; it proposed removing the sole December 27 snapshot.
Quotas 1, 2, 4 and unlimited preserved the required latest snapshot
of each requested day. The retained fixtures include only the exact
native snapshot IDs and timestamps, not local paths or user names.

```sh
python -S -B examples/restic_daily_review.py examples/restic-daily/snapshots.json examples/restic-daily/dry-run-3.json --keep-daily 3
```

The independent **read-only** review expects the original roster and
one dry-run group. It requires matching full IDs and timestamps and
a complete disjoint keep/remove partition. It checks coverage of the
newest distinct stored local day buckets by latest absolute instant,
and requires a latest snapshot from each requested day. Missing
coverage returns exit 1; invalid or ambiguous input returns exit 2.
Quota -1 in this checker means restic's `unlimited`.

This is not a full retention policy evaluator: it neither checks
extra snapshots nor interprets mixed policy/tag rules, multiple
groups, missing offsets, or sub-microsecond timestamps. It does not
read repository credentials or files, connect to restic, authorize
deletion, or guarantee backup integrity. Review the plan manually
before any actual deletion.
