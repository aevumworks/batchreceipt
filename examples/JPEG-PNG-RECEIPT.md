# Check the oriented pixels, not just the image dimensions

A square photograph can be displayed rotated by its EXIF orientation.
Simply stripping that metadata during JPEG-to-PNG conversion can leave
the raw pixel layout rotated, even when the converter exits successfully
and the dimensions are correct. The desired output here is an upright,
lossless RGB copy of the decoded JPEG, not a visibly similar image.

```sh
python -m pip install pillow==13.0.0
python examples/jpeg_png_receipt.py input.jpg delivered.png
python -m unittest examples.test_jpeg_png_receipt -v
```

Exit 0 means the decoded RGB bytes exactly match after applying the JPEG
orientation, exit 1 means a mismatch, and exit 2 means the check could
not be completed in its supported scope. The tool only reads inputs.
It handles recognized EXIF orientations, single-frame RGB JPEG and
PNG, up to four million pixels per image and 32 MB per file. It rejects
embedded ICC profiles, transparency and non-upright PNG orientation.
Different JPEG decoders can round pixels differently; resizing, color
management, gamma, display behavior and lossy re-encoding are outside
this exact-pixel contract.

## Native converter replay

With an asymmetric synthetic 64 × 64 JPEG, orientation 6 (90 degrees
clockwise), Pillow 13.0.0 and ImageMagick 7.1.1-43, both commands exit
0 and create 64 × 64 RGB PNG files, with no remaining EXIF orientation.

| Actual conversion | Exact decoded RGB | Different RGB pixel positions |
| --- | ---: | ---: |
| Strip metadata only | No | 2,784 of 4,096 |
| Auto-orient before stripping | Yes | 0 of 4,096 |

The test runs only generated fixtures and the locally installed
converter, if available. This is a pipeline configuration difference,
not a defect in ImageMagick. A regular output-existence check cannot
distinguish these two valid files.
