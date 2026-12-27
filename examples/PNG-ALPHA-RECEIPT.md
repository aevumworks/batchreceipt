# Check a transparent PNG on the intended backgrounds

A sprite exported onto white may look identical on white while losing
its transparency. Conversely, changing RGB under alpha zero does not
change a composited image. Both are separate from an exact channel
contract.

```sh
python -m pip install Pillow==13.0.0
python -m examples.png_alpha_receipt approved.png delivered.png --require backgrounds --background '#ffffff' --background '#000000'
python -m examples.png_alpha_receipt approved.png delivered.png --require alpha --background '#ffffff'
python -m examples.png_alpha_receipt approved.png delivered.png --require rgba --background '#ffffff'
```

Exit 0 satisfies the explicitly selected contract, 1 differs, 2 is
unavailable. RGB received images are decoded with implicit alpha 255;
explicit alpha presence is reported independently. Exact alpha/RGBA
comparisons include dimensions; the RGB composite uses Pillow's
sample-space arithmetic on each specified opaque background, not
color-managed display appearance or proof about other viewers.
Color metadata is not compared. Trusted single-frame truecolor RGB8/
RGBA8 only, reference must be RGBA8, no palette/tRNS/non-upright EXIF;
32 MiB/one million pixels, one to eight backgrounds. No files are written.

## Native generated fixture

Pillow 13.0.0 generated four pixels with alpha 0,64,128,255.
Its white RGB composite and an independent ImageMagick 7.1.1-43
white-flatten command produced the same four RGB samples for this
fixture. Results:

| Delivered variant | Alpha matches | RGBA matches | White differences | Black differences |
|---|---|---|---:|---:|
| Original | Yes | Yes | 0 | 0 |
| White-flattened RGB | No | No | 0 | 3 |
| Changed RGB beneath alpha zero | Yes | No | 0 | 0 |

An independent control with non-endpoint RGB values differed by one
sample unit between Pillow and ImageMagick, so exact agreement between
compositors is not assumed. This is a scoped offline artifact contract.
Run the native Pillow regression with
`python -m unittest examples.test_png_alpha_receipt -v`.
