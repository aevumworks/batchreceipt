# Preserve explicitly approved EXIF labels before a transform

[Pillow #11100](https://github.com/python-pillow/Pillow/issues/11100)
reports that TIFF copies and resizes lose EXIF accessible via the
opened image. We reproduced with Pillow 13.0.0 and four synthetic
formats (TIFF, JPEG, PNG, WebP), copy, resize and exif_transpose:
24 actual saved outputs (12 native, 12 selected-label controls).

In all three TIFF native transformations, Make and DateTimeOriginal
disappeared even though output dimensions and pixels matched the
transformed raster. The independent TIFF IFD reader confirms absence.
Other native formats retained those labels but also retained synthetic
GPS metadata. All 12 selected-before controls retained exactly the two
approved labels, omitted GPS and orientation in the observed EXIF,
and matched transformed dimensions; the six TIFF/PNG lossless cases
also matched transformed pixel bytes. The independent TIFF reader
verified both labels and the absence of the selected GPS date.
JPEG/PNG transpose controls used orientation 6; other controls used
orientation 1. Lossy formats do not claim exact pixel equality.

## Explicit preservation policy

`selected_exif(source, plan_bytes, approved_sha256)` checks the opened
source against a caller-approved JSON subset of `make` and
`datetime_original` (printable ASCII). It returns fresh EXIF bytes
with only those approved labels. Capture them before changing the
image. This does not copy GPS, orientation, geometric tags,
thumbnails or arbitrary EXIF. Saving a clean image initialized from
the transformed raster is separate from this helper.

**Do not blindly strip orientation from an unnormalized image.**
The caller must first make the desired pixel orientation and color
handling explicit. A clean-raster example intentionally does not copy
ICC profiles or arbitrary metadata; this is not a general color-safe
conversion tool, anonymization guarantee, or production metadata
preservation recommendation. The tests use invented labels and
locations only, not user photographs.

```sh
python -B -m examples.exif_transform_labels_replay
python -B -m unittest examples.test_exif_transform_labels
```

For TIFFs, verify the saved labels independently using the
[per-page metadata receipt](TIFF-PAGE-METADATA-RECEIPT.md).

## Verify saved single-page classic TIFF without Pillow

Use the same approved JSON (its SHA-256 must be pinned independently).
The verifier rejects changed, omitted, or unapproved selected labels,
any GPS IFD pointer in the main IFD, and orientation other than absent
or 1 (normalized). It refuses multipage TIFF, BigTIFF and malformed
selected evidence. Orientation is a declaration, not a pixel proof.

```sh
python -S -B -m examples.exif_transform_labels delivered.tif approved.json --require-plan-sha256 APPROVED_SHA256
```

Exit 0: selected policy matched; 1: mismatch; 2: evidence unavailable.
This is not a general GPS/privacy scan, full TIFF validation, or proof
of correct image geometry/color. It checks the two selected labels and
main-page declarations only; neither input is modified.

## A successful save can omit nested-only EXIF

[Pillow #11055](https://github.com/python-pillow/Pillow/issues/11055)
reports PNG and AVIF outputs dropping EXIF objects that contain only
nested tags. We tested actual Pillow 13.0.0 with 72 synthetic saves
(three nested-tag combinations, three root-tag configurations,
object/serialized bytes and four formats). Tags were invented capture
dates and GPS date stamps, not actual locations.

| Format | EXIF object preserves selected tags | Serialized bytes preserve selected tags |
|---|---:|---:|
| JPEG | 9/9 | 9/9 |
| WebP | 9/9 | 9/9 |
| PNG | 6/9 | 9/9 |
| AVIF | 3/9 | 9/9 |

The decoder-reported results for the four formats are recorded in
[embedded-exif-observed.json](embedded-exif-observed.json). The three
PNG failures have no root tags; AVIF also fails with only root
orientation. This is a specific synthetic test, not a guarantee of
metadata preservation or a recommendation to copy all metadata.

For an independently approved **static PNG**, the existing label receipt
now reads the stored eXIf chunk directly (without Pillow), then reuses the
classic TIFF child-IFD checker. It verifies the selected Make/date
policy, normal/absent root orientation and absence of a main GPS IFD
pointer. It also refuses ambiguous eXIf chunks, truncated chunks, CRC
mismatches and animation. This reads the EXIF payload, not decoded
pixels, and does not certify absence of all location or private
metadata. AVIF observations above use Pillow's decoder only; the new
independent receipt does not support AVIF.

```sh
python -S -B -m examples.exif_transform_labels delivered.png approved.json --format png --require-plan-sha256 APPROVED_SHA256
```

Use the same approved JSON containing only the explicitly selected
labels and its independently approved SHA-256. An absent eXIf chunk
reports the requested labels missing. Passing serialized **selected**
labels from `selected_exif` (not an arbitrary EXIF clone) succeeded in
a native PNG control, and the independent receipt rejected the original
with unapproved GPS, the nested-only object loss, and a changed date.
No output values or files are modified by the checker.

```sh
python -B -m examples.embedded_exif_replay
python -B -m unittest examples.test_png_exif_labels
```

For photo archive capture-time acceptance including timezone and
subseconds, see [Photo capture-time receipt](PHOTO-CAPTURE-TIME-RECEIPT.md).
The selected-label check above intentionally does not infer a UTC instant.
