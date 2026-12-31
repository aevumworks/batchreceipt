# Photo capture time is not just a date label

A photo import or transformation can preserve every decoded pixel and
the displayed local capture date while removing the original timezone
offset or fractional second. A library may then sort or group it
incorrectly. The native test emits 24 real images (four formats, six
controlled declarations each) using Pillow 13.0.0.

Within each format (JPEG, PNG, TIFF, WebP), all six decoded pixel hashes
match. Only one satisfies the exact independently approved declaration.
The changed offset shifts the declared instant by 13 hours; rewriting
the same instant into UTC preserves the instant but changes the original
declaration. Missing offset is explicitly unknown, never host local time.
Dropping fractional digits changes the nanosecond value or precision.

Save this fictional approval as plan.json:

```json
{"datetime_original":"2026:12:31 23:59:59","offset_time_original":"+08:00","subsec_time_original":"123456789"}
```

```sh
python -m pip install Pillow==13.0.0
python -B -m examples.photo_capture_time_receipt photo.jpg plan.json --require-plan-sha256 APPROVED_SHA256
python -B -m unittest examples.test_photo_capture_time_receipt
```

The checker compares three nested EXIF fields literally and separately
reports the declared UTC instant by exact integer nanoseconds and
fraction digit count. A null fraction means no fractional declaration.
Select these fields from an independently trusted source; the approval
pin is not generated from the output under review.

Exit 0 matches the approved declarations, 1 differs, 2 unsupported or
unavailable. Missing offset or date is a known mismatch but cannot
produce an instant. Invalid date, unknown -00:00 offset, nonstandard
root tags, timestamps outside the supported offset/fraction range or
multiple images are unavailable. This uses Pillow to read EXIF, not a
full container validation or metadata/privacy audit; it does not verify
actual camera time, timezone location, pixels on arbitrary input, or
the behavior of a photo library's database. Native tests use only
fictional images with metadata created in temporary files.

## No-install container reader

For a static PNG or single-page classic TIFF, use the independent
standard-library reader instead of Pillow:

```sh
python -S -B -m examples.photo_capture_time_receipt photo.png plan.json --require-plan-sha256 APPROVED_SHA256 --reader container
```

It reads only the selected nested EXIF ASCII declarations; PNG framing is
checked by the existing static PNG reader. JPEG and WebP still require
the Pillow reader. The native test verifies both readers and both
standalone CLI outcomes on all 12 saved PNG/TIFF controls, with the
independent reader running under Python `-S` (no site packages).

A ready-to-run fictional PNG trio lives in `examples/photo-time-demo`.
Use its independently fixed approval digest:

```sh
python -S -B -m examples.photo_capture_time_receipt examples/photo-time-demo/exact.png examples/photo-time-demo/plan.json --require-plan-sha256 0a48883eb03202cee69ece43e77c2ee07ae109fab388a70c48252e52365f82f0 --reader container
```

Replace `exact.png` with `shift.png` or `date_only.png` to see a
known mismatch without installing anything.
