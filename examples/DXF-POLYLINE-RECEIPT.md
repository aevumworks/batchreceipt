# Same DXF vertices, different curved path

An endpoint-only check can accept a curved line replaced by its chord,
an arc mirrored to the other side, or a previously open path that has
become closed. This read-only modeling QA receipt checks one explicitly
selected direct modelspace LWPOLYLINE against ordered digital vertices:

```sh
python -m pip install ezdxf==1.4.5
python examples/dxf_polyline_receipt.py delivered.dxf --handle 33 \
  --insunits 4 --closure open --vertex 0 0 1 --vertex 10 0 0 \
  --coordinate-tolerance 0.000001 --bulge-tolerance 0.000001
```

Each vertex is X, Y and that vertex's outgoing signed bulge (the tangent
of one quarter of the arc's signed sweep). Zero is a straight segment.
The final vertex's bulge applies to the closing segment only for closed
polylines. An open last vertex must be zero in this intentionally narrow
subset. Coordinate errors are Euclidean distances in declared drawing
units; bulge errors are dimensionless, not distance bounds. Both
tolerances are explicit. Exit 0 matches, 1 differs, 2 cannot review.
The handle and numbers above are fictional: use a separately approved
occurrence, closure and ordered coordinates.

## Native ezdxf 1.4.5 replay

Four separately written and reopened R2010 DXFs all have the exact same
XY vertices (0,0) and (10,0) and unit code 4. Native virtual entities and
bounding boxes independently show the following:

| First bulge | Closed | First segment | Native Y extent | Receipt |
| ---: | --- | --- | --- | --- |
| 1 | No | ARC | -5 to 0 | Match |
| 0 | No | LINE | 0 to 0 | Mismatch |
| -1 | No | ARC | 0 to 5 | Mismatch |
| 1 | Yes | ARC plus closing LINE | -5 to 0 | Mismatch |

All XY errors were zero; bulge errors and closure distinguish the cases.
Original DXF bytes remained unchanged. The tests also refuse a unit
mismatch, missing handle, and nonzero width.

```sh
python -m unittest discover -s examples -p test_dxf_polyline_receipt.py -v
```

Scope: trusted local file at most 32 MiB, 2–256 finite vertices within
absolute XY bound 10^12 and absolute bulge bound 1000, default extrusion, zero
elevation, thickness and width, no zero-length segments. Supported
declared units are codes 1, 2, 4, 5 and 6. No inferred scale, arbitrary
curve fitting, geometric equivalence under reordered/reversed/expanded
vertices, nested block transforms, rendered style comparison, physical
measurement, surveying, construction approval, or certification.
