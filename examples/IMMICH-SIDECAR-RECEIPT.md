# Verify a gallery's selected sidecar, not just the files on disk

For a read-only external media library, distinct full-filename sidecars
can coexist with a legacy stem sidecar. The [Immich XMP documentation](https://docs.immich.app/features/xmp-sidecars/)
describes the normal naming preference. Existing links need a separate
check before trusting the catalog's metadata.

This isolated study executes the exact SHA-pinned tagged v4.0.1 source
methods for candidate selection, file lookup and sidecar check:
[metadata.service.ts](https://github.com/immich-app/immich/blob/v4.0.1/server/src/services/metadata.service.ts),
[asset.util.ts](https://github.com/immich-app/immich/blob/v4.0.1/server/src/utils/asset.util.ts),
and [storage.repository.ts](https://github.com/immich-app/immich/blob/v4.0.1/server/src/repositories/storage.repository.ts).
Node's type stripping runs the extracted methods with real filesystem
access on disposable synthetic files and an in-memory simulated catalog;
logging, enum constants and database I/O are replaced by local adapters.
This is **not** a running Immich server, app, import scheduler, database
migration or metadata parsing test.

Sixteen isolated checks used a real tiny JPEG and silent MP4 with valid
file headers, and actual XML sidecar files. Eight checks differed from
the independent intended pairing. A second same-directory sequence
used both same-stem media files: initially both linked the shared
`moon.xmp`; adding the two distinct full-filename sidecars left both
existing links unchanged; removing **only the synthetic test fixture**
allowed the next explicit sidecar checks to select the distinct companions.
Original media SHA-256 values remained unchanged. No recommendation is
made to remove actual library sidecars; catalog job scheduling and actual
phone display are unverified.

The read-only receipt compares explicitly approved asset/sidecar identities
with an independently obtained catalog manifest. It refuses wrong links,
missing or extra assets and shared sidecars when independent pairs are
expected. It does not infer catalog state from disk names or query a server.

```sh
python -S -B -m examples.immich_sidecar_receipt examples/immich-sidecar-demo/approved.json examples/immich-sidecar-demo/stale-catalog.json --sha256 APPROVED
python -S -B -m examples.immich_sidecar_receipt examples/immich-sidecar-demo/approved.json examples/immich-sidecar-demo/updated-catalog.json --sha256 APPROVED
```

The first returns exit 1; the second exit 0. Both captures are from the
simulated catalog after real filesystem checks, not a production export.
Use the existing [photo/XMP file receipt](PHOTO-XMP-PAIR-RECEIPT.md)
separately to check content and original bytes. For real Immich use, start
with a disposable read-only folder and verify actual displayed metadata
before any import of original media.

Demo approved SHA-256: `e2bac5ee93eb872c481c5f11f68b698492d160aca383600124904a6948371a86`.
