# Did a copied worksheet retain its intended pictures?

A monthly report template can have perfectly copied values and still lose
its embedded pictures. Even a repair that restores the picture count can
put the wrong picture in a cell or move or resize it. openpyxl's
[documented copy behavior](https://openpyxl.readthedocs.io/en/latest/tutorial.html)
excludes pictures and charts; this is a delivery check, not a new bug
claim against openpyxl.

Run from the extracted BatchReceipt development source, using a small
trusted XLSX, Python 3.10+ and no runtime packages:

```sh
python -S -B -m examples.xlsx_picture_anchor_receipt approved.xlsx delivered.xlsx --approved-sheet Template --delivered-sheet Report --require-approved-sha256 APPROVED_SHA256
```

Supply the independently approved original workbook's SHA-256. The two
sheet names may differ; the files may also be identical when inspecting a
copy inside an approved comparison fixture. Exit 0 means the explicit
picture roster matches, 1 means mismatch, and 2 means the evidence is
unavailable. The receipt lists each ordered picture's SHA-256 of embedded
PNG bytes, zero-based column and row with EMU offsets, and EMU extent.
It never edits either workbook. Source bytes are pinned and snapshotted.

The scope is **only** direct embedded PNG pictures declared with
one-cell anchors in the selected sheets. It is not a decoded-pixel,
visual/layout, crop, transform, effective cell-dimension, accessibility,
or general OOXML validator. It rejects other anchor/drawing types,
linked pictures and unsupported relationship targets. The selected
approved sheet must have at least one supported picture. Avoid passing
untrusted or oversized documents.

## Reproduce the experiment

CPython, openpyxl 3.1.5 and Pillow 13.0.0 were used to create one- and
two-picture worksheets at two distinct cell-origin offsets. Each workbook
contains a text control and a copied worksheet. The synthetic PNGs are
16 × 12 red and blue images. No office app or model API is involved.

| Delivery method | Files | Cell control unchanged | Picture receipt match |
| --- | ---: | ---: | ---: |
| `copy_worksheet` alone | 4 | 4/4 | 0/4 |
| Explicit restoration of bytes and anchor | 4 | 4/4 | 4/4 |
| Restored but shifted down one row | 4 | 4/4 | 0/4 |
| Restored but swapped PNG bytes | 4 | 4/4 | 0/4 |
| Restored but differing width extent | 4 | 4/4 | 0/4 |

The positive control and the final three variants have equal picture
counts. Each negative variant changes exactly one declared part of the
picture record. The mechanical reviewer detects all 16 unqualified
copies and accepts the four exact controls; it does not judge visual
acceptability or require that a different intentional layout be rejected
without a corresponding approved contract.

```sh
python -m pip install openpyxl==3.1.5 Pillow==13.0.0
python -B -m unittest examples.test_xlsx_picture_anchor_receipt
```

The native test also runs the dependency-free command with correct and
incorrect source hashes, and verifies that the source bytes are unchanged.
