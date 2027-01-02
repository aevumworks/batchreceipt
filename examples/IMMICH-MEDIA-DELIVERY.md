# Check both media bytes and catalog sidecar bindings before trusting a gallery

The [tagged Immich source study](IMMICH-SIDECAR-RECEIPT.md) established
why an existing readable legacy sidecar may keep winning even after a
new full-filename file appears. A disk-only check is not enough, nor is
a catalog-only check. This read-only delivery receipt requires an
independently approved mapping of original media bytes, full-filename
XMP bytes and asset identities, plus a separately obtained catalog
manifest. It does not access an Immich server or infer ownership from
file names alone.

For each approved media/sidecar pair it checks exact SHA-256, ordinary
local file identity, distinct physical files, and the supplied catalog
link. Legacy stem filenames are reported as warnings: a readable legacy
file is not inherently a failure if the supplied catalog links and all
byte pins actually match. The program does not edit or migrate any
files, extract XMP content, trigger a scan or guarantee phone display.

The actual synthetic JPEG and silent MP4 are paired with individual
sidecars, and the legacy shared stem exists on disk. Both media and
sidecar file hashes match in both situations. The old simulated catalog
fails; the separately captured updated mapping passes even with a legacy
path present in this local control. Swapped XMP bytes, missing video
and duplicate physical sidecars are rejected even when a catalog
claims the correct names. Tests use disposable copies only.

```sh
python -S -B -m examples.immich_media_delivery examples/immich-media-delivery-demo examples/immich-media-delivery-demo/approved.json examples/immich-media-delivery-demo/stale-catalog.json --sha256 APPROVED
python -S -B -m examples.immich_media_delivery examples/immich-media-delivery-demo examples/immich-media-delivery-demo/approved.json examples/immich-media-delivery-demo/updated-catalog.json --sha256 APPROVED
```

First returns exit 1, second returns 0. Exit 2 means evidence unavailable.
The example manifests derive from a simulated catalog, not an actual
gallery export. Use a stable trusted local directory; explicit relative
paths, up to 512 pairs, 512 MiB per media file and 2 GiB total.
A full metadata verification still requires a separate content/viewer test.

Demo approved SHA-256: `24ec42a31964efc68f1496b95590f96c3ff8761cec9218ad904d940cf2690253`.
