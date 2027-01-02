# Reconcile a backup restore without overwriting the original tree

When a mixed restore can incorrectly reuse hard-linked local bytes
([observed Restic behavior](RESTORE-FILE-RECEIPT.md)), restore the
snapshot to a separate empty stage first. Choose the origin of every
desired output file explicitly, and construct a **new** tree instead of
restoring on top of existing work.

This local standard-library tool does not run Restic, choose conflict
winners, modify inputs, delete files, or merge into an existing
directory. It combines an independently approved plan with the actual
selected source files:

```json
[{"path":"a.txt","source":"local","sha256":"APPROVED_LOCAL_DIGEST","mtime_ns":1749283750000000000,"link_group":"local"},
 {"path":"b.txt","source":"snapshot","sha256":"APPROVED_SNAPSHOT_DIGEST","mtime_ns":1577934245000000000,"link_group":"saved"},
 {"path":"c.txt","source":"snapshot","sha256":"APPROVED_SNAPSHOT_DIGEST","mtime_ns":1577934245000000000,"link_group":"saved"}]
```

Paths are relative to the selected root and are identical in the new
tree. The plan requires pinned per-file content, optional exact source
and output mtime, and independently specified link groups. Use a distinct
group for a preserved local file and a different snapshot file. Names
sharing a group must have exactly equal bytes and timestamps; conflicts
are refused before creating the output. Equal content in different
groups remains physically separate. New hard links refer only to the
new tree, never the source inodes.

```sh
python -S -B -m examples.restore_reconcile local stage approved.json new-tree \
  --plan-sha256 APPROVED_DIGEST
```

Exit 0 confirms selected output bytes, times and link relationships
through the independent existing file receipt. Exit 2 is unavailable
or refused. New output directory must be outside either source tree,
must not exist, and its parent must already exist. Stable trusted
local files only, up to 512 files / 64 MiB aggregate. Null mtime means
no timestamp requirement; the source timestamp is still used for the
copy. Not a general backup restore engine, not an OS sandbox, and
not an ACL, file mode, sparse file, full archive or extra-file verifier.
A physical failure during output can leave an incomplete new directory:
never use it as a verified delivery. No automatic cleanup or overwrite.

## Native end-to-end controls

The official Restic 0.19.0 and 0.20.0 Linux binaries each restored a
three-name hard-linked synthetic snapshot into an empty stage. Each
stage was independently verified. Two reconciliation cases per version
preserved an existing local file (different or identical content) and
added the two remaining snapshot names. All four produced verified
new trees, preserved local bytes and exact timestamp, linked only
within the intended new group, and refused an existing destination.
Both input roots and the pinned plan remained unchanged.

[0.19.0 observed](restic-reconcile-0190-observed.json) ·
[0.20.0 observed](restic-reconcile-0200-observed.json).

```sh
python -S -B -m unittest examples.test_restore_reconcile examples.test_restore_file_receipt
python -B -m examples.restore_reconcile_native /path/to/restic
```
