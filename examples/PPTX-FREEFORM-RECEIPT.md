# Review delivered PPTX freeform vertices

A straight polygon may be present in a generated slide yet use the wrong
coordinate origin. The documented python-pptx builder uses one common
local coordinate system, rounds coordinates to integers and converts
its scale to EMU. See [issue #1156](https://github.com/scanny/python-pptx/issues/1156)
and its existing explanation. This is a caller-contract check, not a
claim of a python-pptx defect.

The dependency-free receiver reads an explicitly approved numbered XML slide
part and a direct shape ID, reconstructing its ordered vertices in slide
EMU using exact rational arithmetic. It compares these with an independent
plan, preserving closure. It accepts only one straight contour, nonzero
bounds and no rotation or reflection. It does not resolve slideshow order,
groups, curves, styling, rendering, or other shapes on the slide.

Plan example:

```json
{"slide_part":"ppt/slides/slide1.xml","shape_id":2,"vertices":[[100,200],[500,200],[300,600]],"closed":true}
```

```sh
python -m examples.pptx_freeform_receipt delivered.pptx plan.json --plan-sha256 APPROVED_SHA256
```

Keep the plan independently of the producer; exit 0 exact match, 1
coordinate/closure mismatch, 2 unavailable or unsupported. No package
is changed. Coordinates in the plan are integer EMU (914,400 per inch).

Native replay with python-pptx 1.0.0 and 1.0.2 each makes 24 actual
packages: four point sets, two closure states and three coordinate modes.
All 16 correctly specified absolute-EMU and scaled-local cases match; all
eight mixed-origin cases differ. This checks decoded XML projection, not
PowerPoint rendering.

```sh
python -B -m examples.pptx_freeform_replay
python -B -m unittest examples.test_pptx_freeform_receipt
```

Captured outputs: [1.0.0](pptx-freeform-100-observed.json),
[1.0.2](pptx-freeform-102-observed.json).
