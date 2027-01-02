# Verify a bookmark backup before relying on it

A metadata export and the original saved files may be different deliveries.
For the Karakeep v0.36.0 [export mapping](https://github.com/karakeep-app/karakeep/blob/v0.36.0/packages/shared/import-export/exporters.ts)
and [backup worker](https://github.com/karakeep-app/karakeep/blob/v0.36.0/apps/workers/workers/backupWorker.ts),
the projected rows cover links and text, while standalone assets are omitted
and captured page bytes are not included in the JSON ZIP. This is a scope
limitation, not a new upstream bug.

This read-only example checks two independently approved things:

* the exact multiset of exported lists and bookmark metadata rows (including
  list membership, tag order, title, timestamp, notes and archived state);
* a separate ZIP of original evidence, matching approved relative member
  names and SHA-256 digests, including duplicate content under different names.

For the second ZIP, establish the expected file paths and hashes independently
before migration. A path can encode the approved bookmark/capture identity.
The example does not discover native server asset paths, create an actual
server backup, validate a restoration, authenticate the manifest, or guarantee
that the approved plan describes your entire collection. Exact ordering of
fields inside arrays is part of this narrow profile. Use trusted owned ZIPs;
no files are extracted or modified. Metadata ZIP must contain a single
`karakeep-backup-*.json` member. Both ZIPs are bounded to 32 MiB uncompressed and
4096 members; Python standard library only.

```sh
python -I -S examples/bookmark_backup_receipt.py approved.json backup.zip --plan-sha256 <approved-plan-digest> --evidence-zip originals.zip
```

The plan has `lists` and `bookmarks` arrays of exact approved exported rows,
and `evidence`, a map from approved relative file path to SHA-256. Explicitly
use an empty evidence map only for a metadata-only scope. Exit 0 means the
approved scope matches, exit 1 means mismatch or missing required files, exit 2
means unavailable or invalid evidence. Receipt logs counts rather than
private bookmark URLs or filenames.

The captured fictional data in this repository is from Node 24.24 executing
the tagged exporter mapping body on 24 synthetic bookmarks (8 links, 8
text, 8 assets). The test's list definitions are invented. The source mapper
input consisted of independent fictional values; the worker's null-content
filter was applied locally. The actual server, app and worker were not run.
Python creates ZIP fixtures that mirror the single JSON member. The tests
reject a wrong tag, duplicate/missing row, wrong list membership or parent,
missing/extra originals, and swapped byte ownership; existing files stay
unchanged.

```sh
python -S -B -m unittest examples.test_bookmark_backup_receipt
```

[Download the offline bookmark-backup kit](bookmark-backup-kit.zip). Extract
it to an empty directory, then follow README.md for three independently
reproducible verdicts: metadata alone is insufficient, all originals match,
and two same-size original files are assigned to the wrong paths. A known
SHA-256 pins the approved synthetic plan. No server or dependency install
required.
