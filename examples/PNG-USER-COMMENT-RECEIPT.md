# Screenshot captions may be in UserComment rather than Description

[Immich #34658](https://github.com/immich-app/immich/issues/34658)
reports screenshots where UserComment is declared but ImageDescription
and Description are absent. This independent file-format study does not
run the Immich server or claim its importer has been fixed.

Actual Pillow 13.0.0 produced six invented 32×32 PNG files, all with
identical decoded pixels, containing EXIF comment only, XMP comment only,
both comments, all four selected tags, conflicting description/comment,
or no tags. The independent container reader distinguishes each field.
Pillow independently reads the same root description and EXIF comment
in these fixtures; XMP is read from the actual embedded XML. Three
fixtures have only comments, despite their identical pixel hashes.

The read-only selected declaration receipt accepts a PNG with nested
EXIF UserComment ASCII prefix (BYTE/UNDEFINED storage), root ASCII
ImageDescription, and embedded uncompressed XMP description/default
UserComment in the selected simple Alt form. It does not decode other
EXIF comment character sets, alternate XMP layouts or infer a
description fallback policy. Absence and empty text are distinct.
A source comment and a description may intentionally differ.

Prepare an approved plan with four explicit fields (strings or null):
`image_description`, `exif_user_comment`, `xmp_description`,
`xmp_user_comment`.

```sh
python -S -B -m examples.png_user_comment_receipt file.png plan.json --require-plan-sha256 SHA256
python -S -B -m unittest examples.test_png_user_comment_receipt
```

Exit 0 matches the selected stored declarations, 1 differs, 2 unavailable.
No file is changed, no photo is uploaded, and the receipt does not
validate the whole image or any application-derived caption. Native replay
with optional Pillow 13.0.0: `python -B -m examples.png_user_comment_native`.
[Actual observations](png-user-comment-observed.json).
