# JPEG pixels can agree while the delivered display turns or flips

When generating thumbnails or converting photographs, compare the
pixels under the orientation policy the recipient needs. Raw decoded
pixels and orientation-corrected pixels are different contracts.

```sh
python -m pip install Pillow==13.0.0
python -m examples.jpeg_orientation_receipt original.jpg delivered.jpg --policy oriented
python -m unittest -v examples.test_jpeg_orientation_receipt
```

The optional receipt requires an explicit policy. It reports SHA-256
of each captured file, the stored EXIF orientation, raw decoded RGB
size/digest, and RGB size/digest after Pillow's documented
[EXIF transpose](https://pillow.readthedocs.io/en/stable/reference/ImageOps.html#PIL.ImageOps.exif_transpose).

| Policy | Equal raw pixels, changed orientation | Exit |
| --- | --- | ---: |
| raw | accepted in fixture | 0 |
| oriented | rejected in fixture | 1 |

Exit 2 means the requested observation is unavailable. Only bounded
trusted RGB JPEGs (32 MiB, 8 million pixels) are supported. Missing
orientation is treated as the default 1; explicit values outside 1–8
are unavailable. The receipt neither writes nor corrects inputs.
It observes exact decoded RGB pixels, not perceptual similarity or
color-managed display output, ICC profiles, complete EXIF validity,
or browser-specific rendering. JPEG recompression may change RGB
even if a viewer sees the same picture.

## Actual eight-orientation experiment

Pillow 13.0.0 created one 40×24 JPEG with red, green, blue and yellow
quadrants. Seven variants change only the serialized EXIF orientation
value; restoring those bytes recovers the entire original file.
All eight raw size and RGB digests match. All seven nonidentity
orientation-corrected digests differ. Independently declared quadrant
permutations matched Pillow and actual ImageMagick 7.1.1-43
`magick -auto-orient` output:

| EXIF | Oriented dimensions | Quadrants TL, TR, BL, BR |
| ---: | --- | --- |
| 1 | 40×24 | red green blue yellow |
| 2 | 40×24 | green red yellow blue |
| 3 | 40×24 | yellow blue green red |
| 4 | 40×24 | blue yellow red green |
| 5 | 24×40 | red blue green yellow |
| 6 | 24×40 | blue red yellow green |
| 7 | 24×40 | yellow green blue red |
| 8 | 24×40 | green yellow red blue |

The ImageMagick control checks classes at four fixed interior points
and output dimensions, not exact pixel equality between decoders.
It is optional when the ImageMagick 7 CLI is absent; the Pillow-only
metadata and exact-pixel check is separately required in native CI.
This is a reproducible local fixture, not evidence of a defect in
a specific camera, image viewer or export tool.
