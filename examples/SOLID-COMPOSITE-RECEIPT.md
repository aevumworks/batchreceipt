# Transparent rotation: black wraparound is not the only dark edge

[MoviePy #2649](https://github.com/Zulko/moviepy/issues/2649) reports
bicubic mask overshoot in the OpenCV-based Rotate implementation.
We ran the actual pinned upstream commit
`211e4b15f6ce4f34a6a9efbfff40590e43a68f77`, OpenCV 4.13.0,
NumPy 2.3.5 and Pillow 11.3.0. No real media or video encoding was used.
The fixture is a solid RGB (240,240,240) square on a solid
(250,250,250) background at four angles: 15, 30, 45 and 60 degrees.

An ordinary source-over sample-space composite of these two colors
must stay between 240 and 250. Its continuous value is
`240*alpha + 250*(1-alpha)` for each channel. In 20 actual
MoviePy frame calculations:

| Variant | Alpha outside [0,1] | Darkest frame sample | Verdict across four angles |
| --- | --- | --- | --- |
| Nearest | None | 240 | 4 pass |
| Bilinear | None | 185–186 | 4 fail |
| Bicubic | 462–506 pixels/frame | 0 | 4 fail |
| Bicubic, clamp mask alone | None | 184–186 | 4 fail |
| Explicit uniform-color foreground with clipped rotated mask | None | 240 | 4 pass |

Bicubic produced 167–177 pixels below 100 per frame. Clipping the
mask alone removed those black pixels, but did not remove the darker
straight-RGB border. Bilinear avoided out-of-range alpha yet still
had dark edges. The last control composites a **known uniform color**
using the clipped mask; all samples match the independent formula
within one RGB8 unit. It is not a proposed general-purpose rotation
algorithm for arbitrary RGB textures, or an assertion that a different
resampling method is always visually preferable.

[Recorded native results](moviepy-mask-observed.json).

## Read-only acceptance for a known-color composite diagnostic

The dependency-free reviewer checks a declared width/height, foreground
RGB8, background RGB8, a separately captured and pinned full-canvas
alpha array (row-major JSON numbers) and raw RGB8 output bytes
(row-major, RGB triples). It reports invalid alpha pixels, pixels outside
the convex color interval, and formula discrepancies >1 sample unit
on valid alpha. No image edits or repairs are performed.

Example plan.json:

```json
{"width":3,"height":1,"foreground":[240,240,240],"background":[250,250,250]}
```

Example mask.json: `[0,0.5,1]`. The correct raw RGB frame has nine bytes
representing triples (250,250,250), (245,245,245), (240,240,240).

```sh
python -S -B -m examples.solid_composite_receipt plan.json mask.json frame.rgb \
  --require-plan-sha256 <approved-plan-digest> \
  --require-mask-sha256 <approved-mask-digest>
```

Exit 0 = valid bound and formula for this known-color test, 1 = mismatch,
2 = invalid/unavailable evidence. This is not a general aesthetic score,
color-managed compositing check, geometry/coverage verifier, premultiplied
alpha repair, or evaluation of arbitrary video imagery. For a meaningful
test, the captured approved alpha must represent the intended shape.

## Reproduction

Retrieve the [exact source archive](https://codeload.github.com/Zulko/moviepy/tar.gz/211e4b15f6ce4f34a6a9efbfff40590e43a68f77).
Its SHA-256 is `8a4e08332e9ad5080ffca374a6f7081cfa65189acf5a1f93a65bb2fb227bab8a`.
Extract it into a new local directory; the replay checks the Rotate.py
source digest and that it imported the selected source tree.

```sh
python -m pip install moviepy==2.2.1 opencv-python-headless==4.13.0.92 numpy==2.3.5 Pillow==11.3.0
python -B -m examples.moviepy_mask_replay path/to/extracted/moviepy-source
python -S -B -m unittest examples.test_solid_composite_receipt -v
```

## A nonuniform-color control: invisible RGB must not alter the composite

Two authored 64×64 RGBA8 inputs have a colored, softly masked disk.
Their alpha bytes and every RGB sample with nonzero alpha are exactly
equal; only fully transparent RGB differs (black versus magenta).
Under the specified sample-space source-over interpretation, those
inputs should remain visually equivalent after alpha-aware filtering.

The same pinned MoviePy/OpenCV source was exercised with bilinear
rotation at the four angles, over two opaque backgrounds (40 and 240).
In all eight straight-RGB MoviePy paired comparisons, **182–193 output
pixels differed** although the two sources' visible content was equal.
A nonnegative bilinear control rotates RGB multiplied by alpha and alpha
together, then composites premultiplied RGB directly on the declared
background. All eight corresponding paired output frames were exactly
equal; no out-of-range output values were clipped. A separate analytic
half-pixel control (opaque RGB200, transparent neighbor, RGB100 background)
gave the expected RGB150 in actual OpenCV.

This is a metamorphic test of hidden-color invariance, not a proof of
all geometric, resampling or color-space properties and not a general
patch for bicubic's negative filter lobes. It intentionally uses
nonnegative bilinear filtering; do not extrapolate to other filters
without checking their premultiplied bounds.

The independent paired reviewer accepts raw straight RGBA8 source bytes
and raw opaque RGB8 output bytes, with an approved plan declaring
source/output [width,height] and background:

```json
{"source_size":[64,64],"output_size":[64,64],"background":[40,40,40]}
```

```sh
python -S -B -m examples.alpha_resample_receipt plan.json a.rgba b.rgba a.rgb b.rgb \
  --require-plan-sha256 <approved-plan-digest> \
  --require-source-a-sha256 <approved-source-a-digest> \
  --require-source-b-sha256 <approved-source-b-digest>
```

Exit 0 means the sources are a nonvacuous equivalent pair and the
non-background output frames agree exactly. Exit 1 indicates a
difference or a trivially all-background output; 2 means invalid evidence.
Two equally wrong non-background renders can still agree: this is not
a geometry/reference-image receipt. The caller is responsible for
collecting both after identical declared transformation settings.

```sh
python -B -m examples.moviepy_hidden_rgb_replay path/to/extracted/moviepy-source
python -S -B -m unittest examples.test_alpha_resample_receipt -v
```

[Actual paired replay](moviepy-hidden-rgb-observed.json).
