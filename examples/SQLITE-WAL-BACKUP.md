# A healthy SQLite backup can still be stale

[SQLite's WAL documentation](https://sqlite.org/wal.html#the_wal_file)
explains that omitting the WAL can lose committed transactions or corrupt
the copied database. The [online backup API](https://sqlite.org/backup.html)
provides a consistent logical backup. This example reproduces that
documented behavior; it is not a new SQLite defect.

For three page sizes, two table sizes, and four committed changes
(insert, update, delete, replace), create private local databases with
a checkpointed initial state and a nonempty WAL. There are no concurrent
writers. Compare a deliberately incomplete main-file-only copy with a
native SQLite backup, checking an independently constructed expected
ordered row roster rather than accepting a successful file copy.

On SQLite 3.55.0, all 24 incomplete copies passed integrity_check; 12
also had the correct row count, but none had the correct content.
All 24 online backups passed both integrity and exact row comparison.
See [actual observations](sqlite-wal-backup-observed.json).

```sh
python -S -B examples/sqlite_wal_backup_replay.py
python -S -B -m unittest discover -s examples -p test_sqlite_wal_backup_replay.py
```

This test only uses invented databases in temporary directories. It is
not an instruction to copy a live application database. Backup consistency
for concurrent writers, external files, application-level recovery and
the point-in-time policy require separate verification.

## Accept a standalone records artifact

For a producer with an independently approved roster of
`{"records":[[1,"expected payload"],[2,"another payload"]]}`, the
following command verifies a **standalone, quiescent** database artifact
with the ordinary table profile `records(id INTEGER PRIMARY KEY, payload TEXT)`.
Compute the roster digest from an independently approved original, not
from the delivered database.

```sh
python -I -S examples/sqlite_backup_receipt.py approved.json delivered.sqlite --roster-sha256 APPROVED_DIGEST
```

The receipt reports missing, extra and changed IDs without displaying
payload text. It refuses adjacent WAL/SHM/journal files, invalid evidence,
out-of-profile tables, files over 32 MiB and rosters over 100,000 rows.
It reviews a private copy and rechecks the original bytes. Exit 0 exact
roster and integrity match; 1 mismatch; 2 invalid or unavailable evidence.
This does not certify every application table, live backup consistency,
external assets or application restore. Do not use on a live database.

[Receipt observations](sqlite-wal-backup-receipts-observed.json) contain
all 48 checks: 24 stale copies refused and 24 online backups accepted.

### Try the actual files offline

[Download the standalone kit](sqlite-backup-kit.zip) (Python 3.10+, no
dependencies), extract it and run `python -I -S sqlite_backup_demo.py`.
All four database files have two rows and pass integrity checks. The
approved rosters distinguish two stale copies from two correct backups:
one wrong payload and one missing/extra identity. The manifest pins each
bundled file and the CLI verifies the expected roster separately.
