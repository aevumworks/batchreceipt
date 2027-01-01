# Picture description delivery in office documents

A visually present image can have an incorrect alternative description,
and a conversion can silently omit a picture entirely. This matters for
accessible presentations and scientific charts. The original [Pandoc
issue #7959](https://github.com/jgm/pandoc/issues/7959) describes a
difference between Word and PowerPoint exports.

In actual, local synthetic Pandoc 3.9 and 3.15 conversions, each version
produces 24 files from a tiny generated chart, varying English/Chinese/
empty description, optional title, and figure/inline placement. All 12
DOCX files per version preserve the expected explicit description. In the
six standalone-figure PPTX outputs, the picture description contains a
media locator instead of the approved description; the other six inline
PPTX outputs have no actual picture declaration. Thus 24 of 48 outputs
match the explicit picture contract. These are structural observations,
not a measurement of screen-reader speech or visual rendering. Empty text
does not establish that an image is decorative, and a caption is not an
alternative description.

## Check an actual delivery

Independently approve an ordered JSON array of picture descriptions:

```json
["Rising bars"]
```

```sh
python -S -B -m examples.office_picture_alt_receipt pptx approved.json delivered.pptx --plan-sha256 APPROVED_SHA256
```

For DOCX, use `docx` as the first argument. This is read-only; no image is
downloaded or document modified. It compares explicit main-document
picture properties (Word) or picture properties in a single physical
slide (PowerPoint). It detects missing or extra pictures, omitted
description attributes, and changed text. It does not certify WCAG,
follow links, render slides, or resolve descriptions inherited from
other structures. Exit 0 exact, 1 different, 2 unavailable.

```sh
python -S -B -m unittest examples.test_office_picture_alt_receipt
python -S -B -m examples.pandoc_picture_alt_native /path/to/pandoc
```

The native replay uses embedded synthetic PNG data under Pandoc sandboxed
conversion, 48 actual read-only CLI checks across the two pinned builds, plus 24
CLI controls on synthetic PPTX copies with known description and wrong
plan digests,
and separately recorded description classes rather than serializing media
locators in reports.
