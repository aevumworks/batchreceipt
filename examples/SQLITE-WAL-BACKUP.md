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
