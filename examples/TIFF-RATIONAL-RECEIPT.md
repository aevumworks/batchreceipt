# Verify TIFF resolution and exposure declarations without decoding pixels

A successful image export and unchanged pixels do not establish that the
numeric metadata survived. Check the selected, independently approved rational
values on a classic single-page TIFF before handoff:

```sh
python -B -m examples.tiff_rational_receipt exported.tiff --expect x_resolution=300 --expect y_resolution=300
```

Use an exact integer or fraction (e.g. `exposure_bias=-1/3`). Exit 0 means
every requested field matches; 1 means a known mismatch, absence, nonfinite
denominator or unsupported selected declaration; 2 means evidence unavailable.
The command reads only a bounded file snapshot and reports its SHA-256 and raw
selected numerator/denominator pairs. It recognizes exposure in the root or
the EXIF child IFD and rejects ambiguous storage. It does not validate TIFF
pixels, resolution units, all metadata, BigTIFF, or multiple main pages.
Specify the resolution values in the existing file's independently verified units.

## Native experiment

[Pillow issue 11231](https://github.com/python-pillow/Pillow/issues/11231)
reports a denominator-zero roundtrip for extreme finite values. On invented
4×4 TIFF files, Pillow 12.2.0 and 13.0.0 produced identical 17-row observations:
10 exact matches, 3 finite but different declarations, 4 zero denominators.
Every pixel was unchanged and Pillow's independently read raw pairs matched
the checker. Extreme values are boundary controls, not realistic camera or
print settings. Normal 72, 300, 600 and fractional declarations were included.
No upstream fix or real archive migration is claimed.

```sh
python -m pip install Pillow==13.0.0
python -B -m unittest examples.test_tiff_rational_receipt
python -B -m examples.test_tiff_rational_receipt
```

The native observations are in [tiff-rational-observed.json](tiff-rational-observed.json).
The read-only checker itself needs only Python's standard library.
