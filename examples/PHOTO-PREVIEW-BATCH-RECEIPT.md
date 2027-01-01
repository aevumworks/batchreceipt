# Photo archive source/preview preflight

Explicitly select a photo and its preview, and pin the source bytes when the original is approved. This read-only batch receipt combines the [filename/header check](IMAGE-SHARE-FORMAT-RECEIPT.md) and [conservative black-preview signal check](PREVIEW-SIGNAL-RECEIPT.md) against the same byte snapshot for each pair. It never guesses source/preview associations or changes files.

Approve JSON such as:

```json
{"version":1,"pairs":[{"id":1,"source":"originals/photo.jpg","source_sha256":"<64 lowercase hex characters>","preview":"previews/photo.webp"}]}
```

Then pin that plan and run:

```sh
python -B -m examples.photo_preview_batch_receipt /path/to/archive plan.json --require-plan-sha256 PLAN_SHA
```

The plan uses 1–16 explicit numbered pairs, distinct relative literal paths under an explicitly selected stable root, no symlinks, and no recursive discovery. At most 64 MiB/file, decoded signal limited to supported single opaque images of 16M pixels. Header checks support JPEG, PNG, WebP, do not decode or guarantee integrity; independent signal section uses Pillow. Unknown source or preview format and unassessable dark source are unavailable, not guessed. Source pin failure does not suppress preview header findings, and a missing preview does not suppress later pairs. Exit 0 all applicable checks pass, 1 assessed review findings, 2 any unavailable evidence; known findings remain visible. Reports IDs and hashes, not image files or paths. This is not image similarity, actual identity, whole-archive completeness, or repair.

Seven actual invented JPEG/PNG/WebP pairs cover a correct preview, wrong extension, collapsed-black preview, missing file, dark source, truncated wrongly named PNG, and incorrect source digest. The last four are unavailable, but the truncated header mismatch remains reported. Source and preview bytes remained unchanged. The underlying signal decoder now also handles ordinary single-frame JPEGs whose Pillow image object lacks n_frames.

```sh
python -B -m examples.photo_preview_batch_native
python -S -B -m unittest examples.test_photo_preview_batch_receipt
```

## Try four actual inventoried pairs

Download the [fixed plan](photo-preview-batch-demo/plan.json) and accompanying [source JPEG](photo-preview-batch-demo/source.jpg), [correct WebP](photo-preview-batch-demo/preview.webp), [mislabeled preview](photo-preview-batch-demo/wrong.jpg), and [black preview](photo-preview-batch-demo/black.png). The missing path is intentional.

```sh
python -B -m examples.photo_preview_batch_receipt examples/photo-preview-batch-demo examples/photo-preview-batch-demo/plan.json --require-plan-sha256 c2bf06efba3bbfd50a41ac256fca33abfc23abd5dc6917cd57924014e021a50d
```

Expected exit 2 (missing file), while the other two known review findings stay available in the [captured receipt](photo-preview-batch-demo/receipt.json).
