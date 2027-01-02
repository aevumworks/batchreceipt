# Establish the intended SQLite backup snapshot

A healthy online backup is not necessarily the snapshot already approved by a
caller. [SQLite's online backup API](https://sqlite.org/c3ref/backup_finish.html)
can restart incremental copying after another connection modifies the source,
and [WAL read transactions](https://sqlite.org/isolation.html) hold a stable
snapshot once they begin reading. These are documented behaviors, not defects.

The [native observations](sqlite-snapshot-backup-observed.json) are 72 private,
invented SQLite 3.55.0 WAL databases (and 72 with [SQLite 3.46.1](sqlite-snapshot-backup-3461-observed.json)): three page sizes, three incremental
step sizes, four committed mutations and two read policies. A second connection
commits one change after the first nonfinal backup callback. In each version, all 72 outputs pass
integrity checks. All 36 unpinned backups capture the later state; all 36 pinned
read-transaction backups retain the earlier independently approved roster.
Update and swap preserve the row count but change row content.

Run the experiment and tests without an external database:
```sh
python -S examples/sqlite_snapshot_backup_replay.py
python -S -m unittest discover -s examples -p test_sqlite_snapshot_stage.py
```

The separate narrow stage tool uses an independently pinned
`{"records":[[1,"expected payload"]]}` approval. Only local WAL databases with
the ordinary `records(id INTEGER PRIMARY KEY,payload TEXT)` profile are
supported. It checks the approved roster in a read transaction, writes a private
candidate using SQLite backup, verifies the candidate independently, and
publishes only to a new path by exclusive hard link. Example for an invented
fixture, with destination directory already present:
```sh
python examples/sqlite_snapshot_stage.py source.db approved.json delivered.db --roster-sha256 APPROVED_DIGEST
```
Exit 0 marks the roster accepted; exit 1 refuses. Wrong approval, changed
approval, mismatching source snapshot, and existing destination are refusals.
The test commits an update from a separate writer after the approval read.

The source connection is read-only but WAL shared-memory bookkeeping may occur;
a read transaction may delay checkpoints. This bounded example is not a
production backup policy, disaster-recovery guarantee, whole-application
validation or a claim about non-WAL or network filesystem operation.
