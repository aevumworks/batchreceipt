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
