# Identical RGB samples can mean different colors

File presence and raw RGB equality are separate from embedded color
profile and color-managed sample equality. For trusted small 8-bit
truecolor, nontransparent, single-frame PNGs, this optional read-only
receipt reports all three independently. The reference must contain a
valid supported ICC profile.

```sh
python -m pip install Pillow==13.0.0
python examples/png_profile_receipt.py approved.png delivery.png --require profile
python examples/png_profile_receipt.py approved.png delivery.png --require managed-rgb
```

Choose the contract: `profile` compares embedded ICC bytes exactly,
**not** pixel values or dimensions; `managed-rgb` compares dimensions and
exact RGB8 bytes after both images are explicitly converted to sRGB with
Pillow/LittleCMS, relative colorimetric intent (1). Raw RGB equality is
reported separately. Exit 0 satisfies the selected check, 1 differs, 2
means unavailable. Missing delivery profiles fail the profile check and
leave managed RGB comparison unavailable, rather than assuming a color
space. The receipt does not infer expected profiles from delivery,
compare physical displays, account for viewing conditions, support
transparency/16-bit/palette/animated PNGs, or promise colorimetric
appearance equality across engines. Exact ICC bytes are intentionally
more restrictive than color profile equivalence. Not an ICC validator
for hostile uploads. File and pixel budgets are 32 MiB, one million
pixels and one MiB embedded profile. No output images are written.

## Actual retag and strip replay

A four-pixel synthetic RGB image is tagged with sRGB via Pillow. A copy
is tagged with a locally installed Adobe RGB 1998-compatible profile
without altering its raw RGB values. ImageMagick then strips the profile
from the original using `-strip PNG24:...`, retaining the RGB8 pixel type.
Observed with Pillow 13.0.0, LittleCMS 2.19 and ImageMagick 7.1.1-43:

| Variant | Raw RGB matches | Profile matches | Explicit sRGB converted RGB matches | Changed converted pixels |
| --- | --- | --- | --- | ---: |
| Original | Yes | Yes | Yes | 0 |
| Retagged, no sample change | Yes | No | No | 4 |
| Profile stripped | Yes | No | Unavailable | — |

The alternate local profile fixture was `compatibleWithAdobeRGB1998.icc`,
SHA-256 `76f4ad83ad4726d33e2291a5b3e3bf4f30b2f723c65a583b74a9365e30e097c7`.
It is not redistributed. Supply an independently available compatible
RGB profile to rerun this optional experiment; different profiles may
produce different values. No real client image or external service is
used. All generated image bytes were unchanged by review.

```sh
python examples/png_profile_replay.py /path/to/trusted-alternate-rgb.icc
python -m unittest discover -s examples -p test_png_profile_receipt.py -v
```

The regression uses generated sRGB profiles without a second external
profile or ImageMagick: a removed profile leaves raw RGB unchanged but
color comparison unavailable; a changed pixel with the same profile
remains a color mismatch. This extends the separate [JPEG–PNG raw
pixel receipt](JPEG-PNG-RECEIPT.md), which intentionally excludes ICC
profiles. It is not a claim that any particular viewer interprets an
untagged PNG incorrectly.
