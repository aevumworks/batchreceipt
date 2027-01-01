# Check bookmark migration before importing

Linkwarden's [official import/export guide](https://github.com/linkwarden/docs/blob/main/docs/usage/import-and-export.md)
distinguishes a bookmark data export from a full archive backup. Its
preserved screenshots, PDFs and page snapshots are not included.
The documented Linkwarden import also flattens collection hierarchy.

## Offline browser version: no Node installation

Download the [standalone HTML file](linkwarden-backup-offline.html) using GitHub's raw/download control, then open it locally in Chrome. Select a backup JSON and enter the separately recorded SHA-256, or select **Try invented sample**. No server is necessary. The page only processes local bytes and renders the receipt as text; it has no external assets or network connections and a restrictive content security policy. A browser without local-file Web Crypto support reports unavailable.

The [browser replay](linkwarden-backup-browser-observed.json) covers the sample and seven uploads, including a known loss with incomplete evidence, wrong hash, malformed JSON and invalid UTF-8. Actual Chromium at a 390 × 844 viewport matched all CLI results with zero HTTP(S) requests. This is a local browser test, not a native Android/iOS compatibility claim. Rebuild with `python -S -B examples/build_linkwarden_backup_html.py`; the build imports the same exact pure receipt functions used by the CLI.

## One-command backup review

Run both independent checks against exactly one approved byte snapshot:

```sh
node examples/linkwarden_backup_receipt.mjs backup.json --require-sha256 <approved-backup-sha256>
```

Record the SHA-256 independently when taking your backup (for example `sha256sum backup.json` on Linux or `Get-FileHash backup.json -Algorithm SHA256` in PowerShell). The report contains only counts, occurrence IDs, hash and outcomes. It never uploads, imports, modifies, or follows the URLs in the backup. A section can be unavailable while the other still reports a known mismatch; exit 2 preserves this distinction and does not conceal the known findings. Exit 0 means both covered sections passed, 1 means both assessed and a finding needs review, and 2 means at least one unavailable or source approval failed. This is not a full migration recovery guarantee.

Try an [invented backup](linkwarden-backup-demo/backup.json) with no installation beyond Node:

```sh
node examples/linkwarden_backup_receipt.mjs examples/linkwarden-backup-demo/backup.json --require-sha256 3c062018e0fa428070491c0b31c2d5ef7e5b4e41674efb8870d0722c769cfbfa
```

Expected exit 1: [captured receipt](linkwarden-backup-demo/receipt.json) identifies the flattened collection 20, newly pinned occurrence 201, and collection 10's predicted reversed manual order. The two existing source-level replays additionally check the combined receipt for all 29 importer invocations without changing their original observations.

## Individual identity and hierarchy checks

This local preflight additionally predicts a more subtle occurrence
identity difference: a pinned link is restored by URL equality, not by
the original occurrence ID. The pinned
[import controller](https://github.com/linkwarden/linkwarden/blob/3299696aadd67a1c17f7a1ae07690e3d75bfe540/apps/web/lib/api/controllers/migration/importFromLinkwarden.ts)
creates collections without parent relations, trims/shortens URLs,
skips invalid nonempty URLs, and compares the restored URL to the
backup's pinned-link URL list. Two distinct bookmarks can have the
same URL but different pinned states.

```sh
node examples/linkwarden_migration_preflight.mjs backup.json
```

Use a trusted stable exported backup with explicit unique positive integer
collection/link IDs and pinned occurrence IDs. The report gives counts and
affected IDs only, not private URLs or account metadata. It never visits
URLs, connects to Linkwarden, changes the backup, or imports anything.
Exit 0 covered fields predicted preserved, 1 potential differences or
unknown URLless items, 2 unsupported/missing evidence. It checks only
the documented source profile, NOT a complete recovery or archive
inventory. Exported accounts, tags, shares, files, media, permissions,
database rules and later versions are outside this contract. Older
backups lacking IDs are unavailable rather than guessed.

## Executed source-level evidence

We ran the exact pinned TypeScript controller and three helpers using
Node 24's native type stripping and an instrumented in-memory storage
boundary. No actual database, server, Docker image, account or
third-party write was involved.

| Invented fixture | Controller status | Covered risk |
| --- | ---: | --- |
| Distinct URLs | 200 | none |
| Same URL, only one pinned, child collection | 200 | second becomes pinned, child flattens |
| Pinned URL with outer whitespace | 200 | restored URL trimmed; pin lost |
| Same URL, both pinned | 200 | none |
| Invalid nonempty URL | 200 | occurrence skipped |

In five real invocations, the independent preflight predictions match
the observed pinned-state changes, skipped link roster and flattened
hierarchy; five actual CLI results also match the function.
[Captured evidence](linkwarden-migration-observed.json) includes exact
source hashes, fixture expectations and observed storage-boundary
calls. This is source-level behavior against mocks, not proof of
an entire live migration. Hierarchy flattening is already documented;
this study is not an upstream bug report or patch.

```sh
node --test examples/test_linkwarden_preflight.mjs
```

The replay accepts a directory containing the four exact pinned public
source files, verifies SHA-256 before execution, and refuses any
different source. See the pinned download commands in
[the native CI workflow](../.github/workflows/linkwarden-migration.yml).
Run only against the identified trusted files. The VM is an
instrumentation boundary, not a security sandbox.

```sh
node --experimental-vm-modules examples/linkwarden-import-replay.mjs /path/to/pinned
```

## Check explicitly saved order before migration

[Linkwarden issue #1989](https://github.com/linkwarden/linkwarden/issues/1989) describes a collection ordering concern after backup restore. In the same pinned revision, the [export controller](https://github.com/linkwarden/linkwarden/blob/3299696aadd67a1c17f7a1ae07690e3d75bfe540/apps/web/lib/api/controllers/migration/exportData.ts) returns user fields and link records; the [import controller](https://github.com/linkwarden/linkwarden/blob/3299696aadd67a1c17f7a1ae07690e3d75bfe540/apps/web/lib/api/controllers/migration/importFromLinkwarden.ts) creates collections in backup order, does not replay the saved user collection-order array, and regenerates link ranks by oldest-first timestamp. [The single-collection custom sort](https://github.com/linkwarden/linkwarden/blob/3299696aadd67a1c17f7a1ae07690e3d75bfe540/apps/web/lib/api/controllers/links/getLinks.ts) reads the persisted rank then ID descending.

```sh
node examples/linkwarden_order_preflight.mjs backup.json
```

Exit 0 indicates no difference in covered explicit ordering; 1 means the saved collection-order roster needs review and/or a predicted manual link-sequence change; 2 means unavailable evidence. Reports occurrence IDs only, not bookmark names/URLs. Requires explicit unique IDs, finite saved link ranks, canonical UTC timestamps with milliseconds, valid nonempty URL strings, and a collection-order roster referencing the backup. This does not guarantee actual sidebar layout, database ordering, or migration completion. The separate earlier preflight checks other fields, including skipped links.

24 actual pinned importer executions use 6 saved rank permutations × tied/distinct dates × empty/explicit collection-order roster. The independent predictions matched mock storage ranks for both collections in all cases: 20 manual link-sequence changes, 4 link-order matches, 12 explicitly saved collection rosters not replayed; 2 controls passed both checks. No real server, database, user backup, or third-party requests. Re-run the pinned source replay with `node --experimental-vm-modules examples/linkwarden-order-replay.mjs /path/to/pinned`; [captured evidence](linkwarden-order-observed.json).
