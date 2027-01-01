# Check bookmark migration before importing

Linkwarden's [official import/export guide](https://github.com/linkwarden/docs/blob/main/docs/usage/import-and-export.md)
distinguishes a bookmark data export from a full archive backup. Its
preserved screenshots, PDFs and page snapshots are not included.
The documented Linkwarden import also flattens collection hierarchy.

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
