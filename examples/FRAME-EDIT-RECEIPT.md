# A frame count can discard an in-memory image edit

[Pillow #11213](https://github.com/python-pillow/Pillow/issues/11213)
describes edits lost when reading the frame count. We constructed
three-frame 12 × 10 grayscale TIFF, GIF and animated PNG files
with distinct original frame pixels, and edited one 30-pixel
rectangle on frame 0 or 1. The six operation orders include no
metadata reading, count/animation flag before or after editing,
and editing a detached RGBA copy before reading the original count.

Each Pillow version (12.2.0 and 13.0.0) produced 36 actual PNG
deliveries from those source files. The captured results were
identical across versions: five deliveries lost all 30 edited
pixels. Late `n_frames` lost the edits for both selected TIFF
and both selected GIF frames; late `is_animated` lost the edit
for GIF frame 0. Animated PNG did not lose edits in these cases.
All 12 detached or count-before-edit deliveries passed their
pixel contract, as did the no-query controls. The early-animation
flag controls also passed. The independent ImageMagick decoder
agreed on every output RGBA byte, not just the edited rectangle.
All original source file hashes remained unchanged.

[Actual two-version capture](frame-edit-observed.json).

## Review your own explicitly approved single-frame edit

For a new PNG exported from frame index 1 of a pinned source,
where the approved operation paints the half-open rectangle
x ∈ [2, 8), y ∈ [2, 7) solid gray (RGBA 200,200,200,255):

```sh
python -B -m examples.frame_edit_receipt source.tiff edited.png \
  --require-source-sha256 APPROVED_SOURCE_SHA256 \
  --frame 1 --rect 2 2 8 7 --rgba 200 200 200 255
```

The approved source hash must come from the independently
selected original, before production. The reader uses Pillow
to decode that frame, independently replaces exactly the
approved pixel rectangle in a reference buffer and compares all
RGBA samples against the delivered single-frame PNG.
It returns 0 for a match, 1 for a pixel difference, 2 for
unavailable evidence, including a wrong original pin or invalid
dimensions. It does not edit either file, correct a lost edit,
approve an entire animation, verify visual color management, or
validate every possible edit operation. A 16 MiB source/output
limit and one-million-pixel source frame limit bound the reader.

Use separate, independently approved edit parameters instead
of deriving the expected patch from the producer's output.
Reading metadata before modifying, or editing a detached copy,
are confirmed controls for these particular inputs, not an
upstream patch or a promise for all codecs.

## Reproduce

Install either tested Pillow version and have ImageMagick
(`magick` or `convert`) available, then run from the repository root:

```sh
python -B -m examples.frame_edit_native
python -B -m unittest examples.test_frame_edit_receipt
```

No private images, server or paid service are involved.
