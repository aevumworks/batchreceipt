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

## Practical conversion workflow: JPEG to PNG with metadata stripped

A recipient may need a metadata-free PNG that looks like the original
photo after orientation. Use the explicit PNG delivery option:

```sh
magick input.jpg -auto-orient -strip PNG24:delivered.png
python -m examples.jpeg_orientation_receipt input.jpg delivered.png --policy oriented --delivered-format png
```

The command compares exact Pillow-decoded RGB8 pixels, not file hashes
or total bytes across formats. Output PNG support is opt-in and limited
to a single opaque 8-bit truecolour image. Palettes, alpha, transparent
RGB, higher bit depth and animated PNG are outside the scope. The
approved source remains an ordinary RGB JPEG. No color profile
or color-management equivalence is implied.

A native ImageMagick 7.1.1-43 batch replay uses eight independently
declared source IDs, each with the same stored JPEG image and its own
orientation. Both conversion batches exit zero for every input,
both deliver the complete expected PNG roster, and both pass the
ordinary BatchReceipt `--verify-stage` nonempty-file contract.

| Actual producer flags | Delivered files | Oriented RGB matches | Inputs requiring review |
| --- | ---: | ---: | --- |
| `-strip` | 8/8 | 1/8 | frame-2 through frame-8 |
| `-auto-orient -strip` | 8/8 | 8/8 | none |

The first producer removes the orientation information without
applying it. The second applies it before stripping. In this particular
fictional fixture the Pillow-oriented RGB8 results match the lossless
PNG pixels exactly after the second conversion. This does not imply
universal decoder equivalence or that a recompressed output should be
bit-exact. No user input or automatic retry is involved.

```sh
python -m unittest -v examples.test_jpeg_png_conversion_receipt
```

The required native Pillow test also saves raw and orientation-corrected
PNG fixtures without relying on ImageMagick. The separate ImageMagick
test is optional when its CLI is absent.
