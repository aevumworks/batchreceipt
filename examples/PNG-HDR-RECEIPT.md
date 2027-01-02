# HDR PNG static light-level declaration acceptance

[OpenImageIO #5791](https://github.com/AcademySoftwareFoundation/OpenImageIO/issues/5791)
reports that a 16-bit PNG round trip drops the cLLI chunk while keeping
the RGB samples and cICP. The [PNG Third Edition cLLI specification](https://www.w3.org/TR/png-3/#cLLI-chunk)
defines two four-byte unsigned integers in units of 0.0001 cd/m².
Zero represents an unknown value, not a missing chunk.

Actual OpenImageIO 3.2.3.0 Python wheel, ImageBuf read and write with
UINT16, two small invented RGB16 images × five cLLI states:
absent, both unknown, known, fractional stored values, and one
unknown. All 10 actual files preserve decoded RGB16 samples and cICP.
All eight source files with cLLI lose that declaration. Both absent
controls remain absent. No HDR brightness calculation or display
calibration is inferred from these invented declarations.

## Verify actual files without OIIO or Pillow

```sh
python -S -B examples/png_hdr_receipt.py examples/png-hdr-demo/source.png examples/png-hdr-demo/source.png --source-sha256 7f40849130c1ee9feaf3fa737caf4ef11db75f4a180fe744bc5bb999950bbdb3
python -S -B examples/png_hdr_receipt.py examples/png-hdr-demo/source.png examples/png-hdr-demo/oiio-copy.png --source-sha256 7f40849130c1ee9feaf3fa737caf4ef11db75f4a180fe744bc5bb999950bbdb3
```

First exits 0, second 1 although pixels match; unavailable/malformed
input exits 2. The approved source is byte-pinned. The independent
standard-library reader checks CRC, bounded noninterlaced opaque RGB16
scanlines including all five PNG filters, raw decoded sample hash,
cICP bytes, and original integer cLLI values. It distinguishes
missing, present-unknown and present-known, with no float rounding.
It does not validate all PNG semantics, other color metadata, ICC
precedence, HDR display pixels, or luminance accuracy.

Three tests and a pinned native capture:
`python -S -B -m unittest examples.test_png_hdr_receipt`,
`python -B -m examples.png_hdr_native` with OpenImageIO 3.2.3.0.
The examples are invented, not source media downloads.

For verified unchanged PNGs with a missing declaration, see [Explicit cLLI recovery](PNG-HDR-RESTORE.md).
