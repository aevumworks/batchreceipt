# Verify an explicit PNG description clear

A media-editing operation can keep every pixel while leaving an old caption
in place, or omit metadata instead of writing a requested empty value.
[Immich #34647](https://github.com/immich-app/immich/issues/34647)
is an example of the broader empty-versus-absent issue in a bulk editing
UI. This independent local-file experiment does not run Immich or claim
to reproduce its UI bug.

## Actual file evidence

Eight synthetic RGB8 PNG delivery controls written with Pillow 13.0.0:
explicit empty iTXt and tEXt, deliberate absence, unchanged old caption,
Unicode caption, changed pixels, and Pillow's default resave. All metadata-only controls are evaluated against an explicit state;
the pixel-changed control fails despite a correct empty description.
In particular, default resave omitted the description rather than
producing a present empty value. Raw PNG text chunk declarations and
Pillow's decoded metadata must agree. A wrong approved-source pin
returns unavailable. Each command checks decoded RGB
size and pixel digest against an approved source.

## Use on a trusted local PNG

```sh
python -m examples.png_description_receipt original.png delivered.png --require-approved-sha256 APPROVED_SOURCE_SHA256 --description ""
```

Use `--expect-absent` instead when the explicit policy requires that the
description field not exist. For a nonempty caption, give its literal
value in `--description`. No metadata is added, removed, or rewritten by the
receipt. A change to other metadata is not checked.

Exit 0 = requested description and decoded pixel identity match,
1 = different, 2 = unavailable (wrong source pin, unsupported declaration,
file or image size, decoder disagreement). The receipt supports trusted
single opaque RGB8 PNGs up to 16 MiB and 8 million pixels with at most one
uncompressed tEXt/iTXt Description declaration. Compressed descriptions,
duplicate declarations, other image formats and general metadata integrity
are out of scope. The limits are not a security sandbox.

```sh
python -S -B -m unittest examples.test_png_description_receipt
python -B -m examples.png_description_replay
```
