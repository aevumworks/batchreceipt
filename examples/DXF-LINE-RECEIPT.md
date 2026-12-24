# Check a known-length straight DXF line

A vector drawing can retain the same numerical coordinates while the
document declares different units. This optional, read-only check
compares the length of **one explicitly selected direct modelspace
LINE** against an independent known length and explicit tolerance.

```sh
python -m pip install ezdxf==1.4.5
python examples/dxf_line_receipt.py drawing.dxf --handle 2F \
  --expected-mm 1200 --tolerance-mm 0.001
```

The handle, reference length and tolerance above are fictional; use a
known corresponding line, independently approved reference value and
appropriate tolerance for your own file. The check uses the document's
reported `$INSUNITS` and the Euclidean endpoint length. It accepts
only the declared international inches, feet, millimeters, centimeters
and meters, and refuses missing, unitless or unsupported units. It does
not infer scale, correct coordinates, search for a matching line, follow
block inserts or external references, evaluate dimensions, or validate
other entities or the entire drawing. It limits inputs to 32 MiB.

Exit 0: the selected length agrees within the supplied tolerance.
Exit 1: it differs. Exit 2: the comparison cannot be made. The tool
does not modify the drawing. The JSON report includes numeric lengths;
keep it local if sensitive. This is a limited digital-delivery
diagnostic, **not** surveying, engineering measurement, construction
verification or a certificate of drawing correctness.

## Replay using real ezdxf 1.4.5

The [ezdxf document management docs](https://ezdxf.readthedocs.io/en/stable/drawing/management.html)
specify that new documents default to meters, while
[unit handling docs](https://ezdxf.readthedocs.io/en/stable/concepts/units.html)
explain the limited role of document unit metadata. Four tiny fictional
R2010 DXFs each contain one LINE. The files were saved, reopened and
inspected. With an independent fictional reference of 1,200 mm:

| Writer configuration | Raw line length | Declared units | Interpreted mm | Receipt |
| --- | ---: | --- | ---: | --- |
| Default units | 1,200 | meters | 1,200,000 | mismatch |
| Explicit mm | 1,200 | millimeters | 1,200 | match |
| Explicit meters | 1.2 | meters | 1,200 | match |
| Unitless | 1,200 | unspecified | unknown | unavailable |

This is normal documented library behavior, not a CAD viewer bug.
The same raw coordinate length (and same number of LINE entities)
cannot distinguish the first two files. The explicit meter control
also shows that different raw coordinates can represent the same
known length. No real architectural or customer drawing was used.

```sh
python -m unittest discover -s examples -p test_dxf_line_receipt.py -v
```

The actual file replay also verifies that file hashes stay unchanged
and that a missing units variable or a block-member handle is refused.
The integration tests are skipped if ezdxf is not installed.
