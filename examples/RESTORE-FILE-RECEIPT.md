# Verify a mixed backup restore separately from its exit status

A restored missing file can have the same bytes as a newer local
hard-linked sibling, not the saved snapshot. [Restic #22327](https://github.com/restic/restic/issues/22327)
reports that the actual native restore exits successfully despite this
difference. This independent receipt checks declared file contents,
mtime and relationships between the listed files, not the producer's
verification summary.

Each approved row names an explicit relative regular-file path, expected
SHA-256, exact mtime in nanoseconds (or null when unconstrained), and
a nonempty link-group label. Equal groups must refer to the same inode;
distinct groups must refer to different inodes among the listed files.
Build and pin your plan from the approved snapshot and pre-existing
local file state **before** restoring. Never derive expectations from
the possibly incorrect restored files.

```json
[{"path":"a.txt","sha256":"EXPECTED_LOCAL_DIGEST","mtime_ns":1749283750000000000,"link_group":"local"},
 {"path":"b.txt","sha256":"EXPECTED_SNAPSHOT_DIGEST","mtime_ns":1577934245000000000,"link_group":"snapshot"}]
```

```sh
python -S -B -m examples.restore_file_receipt restored approved.json \
  --plan-sha256 APPROVED_DIGEST
```

Exit 0 means all listed contracts agree, 1 detects missing or changed
files or link relationships, 2 means unavailable or unsupported evidence.
Use stable trusted local directories; no following symlink entries in
the selected path, special files, arbitrary filesystem scans, or writes.
Supports up to 512 specified files and 64 MiB total read bytes. Only
listed paths are compared; extra files, directory metadata, permissions,
ACLs, unlisted hard links and snapshot completeness are not verified.
Inode identity and nanosecond timestamps must be available on the
target filesystem. This is not an OS sandbox or a recovery utility.

## Actual local restore results

Official Linux amd64 release binaries of Restic 0.19.0 and 0.20.0,
checked against their release SHA256SUMS, each ran six real restores
from a separate invented local repository. Both tested overwrite modes
were exercised with empty, different-content existing, and
same-content existing targets. All 12 exited 0.

- Four empty-target restores match the approved snapshot bytes, mtime
  and link group.
- Four different-content restores keep the local bytes in a.txt but
  incorrectly put those bytes in b.txt; the receipt rejects all four.
- Four same-content restores have matching bytes but change the
  existing file's mtime and merge the independently approved link groups.
  All eight mixed restores report verifying zero files.

The link and time expectations are an explicitly selected preservation
contract; no claim is made that every application must use that policy.
When a mixed restore is risky, stage it in a new empty directory and
independently verify it before deciding how to reconcile existing files.
No existing user backups or production files were accessed.

[0.19.0 observed](restic-file-0190-observed.json) ·
[0.20.0 observed](restic-file-0200-observed.json).

```sh
python -S -B -m unittest examples.test_restore_file_receipt
python -B -m examples.restore_file_native /path/to/restic
```
