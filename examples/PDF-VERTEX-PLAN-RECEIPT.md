# Check a newly created PDF annotation against a coordinate plan

The existing [annotation occurrence review](PDF-MERGE-RECEIPT.md) compares
against an original PDF. New creation often has no reference PDF at all:
the approved original is a decimal coordinate list. The new reader-only
receipt takes an independently pinned JSON plan, not a second PDF authored
by the same constructor.

For [pypdf #4770](https://github.com/py-pdf/pypdf/issues/4770), three native
versions (6.21.4, 7.3.0, 7.4.2) wrote and re-read 72 ordinary invented
Polygon/PolyLine annotations: six shapes, two types, two modes on each
version. The 30 fractional default outputs disagree at vertices even
when rectangles and counts match; six integer controls and all 36
explicit FloatObject vertex controls match the independent plan.
The coordinates are simple bounded decimals; this is not a rendering,
certified measurement, high-precision PDF lexical parser, or arbitrary
annotation validator.

The plan declares pages in order, each as an ordered annotation list:
```json
{"pages":[[{"subtype":"/Polygon","rect":["10.5","20.25","70.125","50.75"],
"vertices":["10.5","20.25","30.5","50.75","70.125","30.5"],"flags":0,"intent":"/PolygonCloud"}]]}
```

```sh
python -m examples.pdf_vertex_plan_review approved.json actual.pdf --plan-sha256 <approved-plan-hash>
python -m examples.pdf_vertices_native
```

Requires pypdf. The receipt reports differing page/annotation positions
and fields, count mismatch or missing/extra pages. It does not edit the
actual file, reconstruct missing vertices, or substitute a generated
reference PDF for an independent plan. Other annotation types/appearance
streams are outside the supported narrow declaration subset.
