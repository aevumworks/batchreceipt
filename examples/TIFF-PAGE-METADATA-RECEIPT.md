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
