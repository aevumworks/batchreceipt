# TIFF page metadata receipt

A 3-page TIFF may retain exactly the same decoded pixels while losing
capture metadata on particular pages.

[Pillow #11057](https://github.com/python-pillow/Pillow/issues/11057) describes
a multi-page nested-IFD offset issue. Independently, actual Pillow 13.0.0
writes three synthetic pages in each of RGB/RGB/RGB, RGB/L/RGB and L/RGB/L.
Passing an Exif object loses both selected nested date tags across all three
pages. Passing serialized Exif bytes retains the selected tags in the
same-mode fixture, but loses or misreads them on the middle page of both
mixed-mode fixtures. The fixture-specific corrected offsets preserve every
decoded page's pixels and recover correct values when read by Pillow.
A different date deliberately placed on page 2 is also detected independently.

The standard-library inspector compares **only** selected classic TIFF ASCII
tags: camera make (271), Exif DateTimeOriginal (36867), GPSDateStamp (29).
It traverses the main IFD chain with size, entry, page and cycle bounds; checks
selected child IFD pointers, value extents and ASCII terminators. It accepts
legitimate shared IFDs where the selected values agree; it does not infer
that duplicate metadata pointers are intrinsically invalid.

```sh
python -S -B -m examples.tiff_page_metadata_receipt approved.tif delivered.tif \
  --require-approved-sha256 <independently-approved-file-digest>
```

Exit 0 = exact selected metadata on corresponding page ordinals; 1 = count or
field mismatch, including malformed selected child fields; 2 = invalid or
unsupported container/approved evidence. No actual tag values are printed.
BigTIFF, complete EXIF/GPS semantics, image decoding, geometry, photographic
provenance and privacy screening are out of scope. A result is not a full
image acceptance receipt. No files are changed.

```sh
python -m pip install Pillow==13.0.0
python -B -m unittest examples.test_tiff_page_metadata_receipt -v
```

The tests use only invented image pixels and dates; the relocation helper is
for these particular fixtures only and is not a general TIFF repair utility.

## Converted TIFF: retain the declared metadata, not a stale orientation

[Pillow #11100](https://github.com/python-pillow/Pillow/issues/11100) describes
a separate transform-time metadata loss. Pillow 13.0.0 was actually exercised
on 24 fictional image conversions: JPEG, PNG, WebP and TIFF; source orientation
1 or 6; copy, resize or exif_transpose. After saving and reopening, six TIFF
outputs lost both camera make (271) and root DateTime (306). The other 18
retained those two fields. This experiment does not claim preservation of
all metadata in the other formats.

The TIFF decoder applies orientation 6 on load. For these fixtures, writing the
old orientation back onto the already-normalized output would rotate it again.
An independently specified output size, a normal/absent orientation and an
explicit allowlist of two retained literal fields give a narrowly scoped
acceptance check. All six TIFF transforms passed when written with only the
approved two fields; all six stale-orientation controls failed, as did
wrong-size controls. Decoded pixels of the corrected files matched the
in-memory transformed images exactly.

```sh
python -S -B -m examples.tiff_transform_receipt approved.tif delivered.tif \
  --require-approved-sha256 <approved-source-sha256> --width 4 --height 8
```

Exit 0 means the two selected root ASCII fields match exactly (including
absence), the stored dimensions match the declared target, and orientation
is either absent or 1. Exit 1 means a mismatch; exit 2 means unavailable or
unsupported evidence. The checker does not report field values, modify images,
validate pixels, infer the intended transform, assess privacy, or preserve
all metadata. It is limited to single-page classic TIFF, and requires at
least one selected field to be present in the independently pinned source.
Only choose metadata that is intended to survive the conversion.

```sh
python -m pip install Pillow==13.0.0
python -B -m unittest examples.test_tiff_transform_receipt -v
```

## Independent page metadata storage is a separate contract

A same-mode three-page Pillow 13.0.0 output can pass the ordinary
metadata check even though every page points to the exact same two child
IFDs and ASCII values. In a disposable same-mode fixture, a fixed-length
edit of the first page's DateTimeOriginal payload changed the dates shown
by Pillow on **all three pages**. In a separately relocated fixture, the
same edit changed only the first page. Decoded pixels were identical.

If the approved workflow requires independently editable metadata, opt in:

```sh
python -S -B -m examples.tiff_page_metadata_receipt approved.tif delivered.tif \
  --require-approved-sha256 <approved-source-digest> \
  --require-independent-nested-storage
```

The added gate requires selected nested fields on at least two approved
pages, rejects an approved source that already aliases their storage, and
reports exact-address reuse for selected child IFDs or ASCII values across
different page ordinals. Even independently located child IFDs can
reference the same ASCII payload; a separate control detects that case.
Default value comparison is unchanged because shared metadata can be
intentional. This is not a general TIFF validity rule, proof of all
metadata independence, partial-overlap detector, or a repair operation.
Only field names and page ordinals are reported, not metadata values.
Literal tiny classic TIFF structures test both little and big endian
without dependencies; native Pillow tests cover the actual byte-sharing
and page-specific edit consequences.
