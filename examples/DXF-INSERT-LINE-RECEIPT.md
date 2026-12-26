# Same block definition, different placed line

A block definition can retain exactly the same local endpoints while its
modelspace INSERT changes the placed geometry. For digital modeling QA
only, this optional read-only check compares the ordered endpoints of
**one explicit direct planar modelspace INSERT of one LINE** against
independently specified modelspace drawing coordinates:

```sh
python -m pip install ezdxf==1.4.5
python examples/dxf_insert_line_receipt.py delivered.dxf --insert-handle 33 \
  --insunits 4 --start 16 18 --end 4 24 --tolerance 0.000001
```

The numbers and handle are fictional; use an independently approved
occurrence and digital-coordinate contract. The explicit `$INSUNITS` code
must agree with the file (international inches/feet/mm/cm/m supported);
there is no physical unit conversion or inferred scale. The comparison
uses ezdxf's virtual transformed LINE and the Euclidean endpoint errors
in drawing coordinate units. Ordered endpoints are significant. Exit 0
matches within tolerance, 1 differs, 2 cannot review. It reports selected
coordinates, which may be sensitive. It does not modify the DXF.

The narrow supported subset excludes tilted extrusion, nonplanar source
or placement, zero/negative scale, repeated INSERT arrays, attributes,
external references, nested blocks, additional block members and
unsupported unit declarations. The file is limited to 32 MiB. Not a
survey, construction approval, physical measurement, code-compliance
check, certified drawing comparison or proof of complete model fidelity.

## Native ezdxf 1.4.5 synthetic comparison

We wrote and reopened four R2010 DXFs. Each ordinary placement uses a
block base point (1,2), insert point (10,20) and 90-degree rotation. The
approved local line from (0,0) to (3,4), scaled x2/y3, independently gives
placed endpoints (16,18) → (4,24). The second file changes only the x
scale; the third doubles the local offsets about the block base and
halves the instance scales, preserving the approved placed line.

| Fixture | Local endpoints | x/y scale | Native placed start → end | Receipt |
| --- | --- | --- | --- | --- |
| Approved | (0,0) → (3,4) | 2 / 3 | (16,18) → (4,24) | Match |
| Same block, wrong scale | (0,0) → (3,4) | 1 / 3 | (16,19) → (4,22) | Mismatch |
| Different local line, same placement | (-1,-2) → (5,6) | 1 / 1.5 | (16,18) → (4,24) | Match |
| Array INSERT | Approved | 2 / 3 | Unsupported | Unavailable |

All four use the same declared drawing unit code; the independent
reference coordinates are for this fictional model, not real-world
lengths. The test verifies that selecting a different declared unit
code refuses the comparison and that the files remain byte-identical
after review. It is a separate companion to the [direct LINE
receipt](DXF-LINE-RECEIPT.md), which deliberately refuses block members.
No real architectural drawing or external reference has been used.

```sh
python -m unittest discover -s examples -p test_dxf_insert_line_receipt.py -v
```
