# Is the delivered compressed TIFF actually BigTIFF?

A large scan or scientific-image export can report success while preserving a
classic TIFF 32-bit offset layout. The choice matters for workflows that
explicitly require 64-bit offsets. See [Pillow issue #11056](https://github.com/python-pillow/Pillow/issues/11056).

The native tiny-fixture replay uses Pillow 13.0.0 in three image modes and
five compression settings (excluding unsupported 16-bit JPEG), with both
requested container kinds. All 28 writes reopened. All 11 compressed
BigTIFF requests actually produced classic TIFF. The 24 lossless Pillow
controls had exact pixels. Separately tifffile 2026.12.12 wrote two-page
uint16 deflate TIFF in both container formats; independent Pillow decoding
matched both original pages for both. No huge image was generated.

## Try captured real writer outputs without installing anything

From an extracted development source ZIP, run:

```sh
python -S -B -m examples.try_tiff_container
```

Two included synthetic two-page uint16 TIFFs have the same approved pixels
and both compression tags equal 8. Pillow requested BigTIFF but wrote a
classic TIFF (960 bytes). tifffile wrote BigTIFF (1,281 bytes). Both match
the original 0–511 pixel sequence in an independent Pillow decode.
The no-install trial verifies fixed fixture digests and five actual CLI
decisions for both source and portable zipapp without writing the
fixtures. It demonstrates container acceptance, not pixel decoding.

Read-only, dependency-free check for an explicitly required output:

```sh
# Expect BigTIFF with two main pages, each TIFF compression tag 32946.
batchreceipt --verify-tiff-container result.tif \
  --container bigtiff --compression 32946 --compression 32946
```

The development source command is `python batchreceipt.py --verify-tiff-container`
with the same arguments, or use the built portable zipapp. The existing
example module also delegates to the same checker.

Repeat `--compression` in approved page order. Codes are exact TIFF tag
values, not interchangeable codec family names (e.g. 8 versus 32946).
Exit 0 means container and ordered main-IFD compression codes match, 1
means a mismatch, 2 means evidence unavailable. Supports classic and BigTIFF
headers, either endian, explicit SHORT compression tags, bounded main
IFD chain with checked seeks; doesn't read the whole image, decode pixels,
inspect tiled/strip payloads or SubIFDs, prove all offsets valid, or repair files.
Use an independently chosen expected container and page roster.

```sh
python -m pip install Pillow==13.0.0 tifffile==2026.12.12 numpy==2.3.5
python -B -m examples.tiff_container_replay
python -S -B -m unittest examples.test_tiff_container_receipt
```
