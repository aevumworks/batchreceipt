"""Read-only digital-coordinate receipt for one simple planar DXF LWPOLYLINE."""
import argparse
import json
import math
from pathlib import Path


def checked_vertices(vertices, closed):
    if not 2 <= len(vertices) <= 256:
        raise ValueError("expected 2–256 vertices")
    if any(len(row) != 3 for row in vertices):
        raise ValueError("expected x, y, bulge at each vertex")
    rows = [tuple(float(v) for v in row) for row in vertices]
    if any(not all(math.isfinite(v) for v in row)
           or max(abs(row[0]), abs(row[1])) > 1e12 or abs(row[2]) > 1000
           for row in rows):
        raise ValueError("nonfinite or out-of-scope vertex")
    links = list(zip(rows, rows[1:]))
    if closed:
        links.append((rows[-1], rows[0]))
    elif rows[-1][2] != 0:
        raise ValueError("open last vertex must declare zero unused bulge")
    if any(a[:2] == b[:2] for a, b in links):
        raise ValueError("zero-length segment unsupported")
    return rows


def inspect(path, handle, units, vertices, closed, coordinate_tolerance, bulge_tolerance):
    import ezdxf

    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("expected a trusted local DXF of at most 32 MiB")
    if (units not in (1, 2, 4, 5, 6) or not all(
            math.isfinite(v) and v >= 0 for v in (coordinate_tolerance, bulge_tolerance))):
        raise ValueError("explicit supported units and finite nonnegative tolerances required")
    expected = checked_vertices(vertices, closed)
    doc = ezdxf.readfile(path)
    if doc.units != units:
        raise ValueError("declared drawing units differ or are unavailable")
    selected = [e for e in doc.modelspace() if e.dxf.handle == handle.upper()]
    if len(selected) != 1 or selected[0].dxftype() != "LWPOLYLINE":
        raise ValueError("select one direct modelspace LWPOLYLINE")
    poly = selected[0]
    if (tuple(poly.dxf.extrusion) != (0, 0, 1) or poly.dxf.elevation != 0
            or poly.dxf.thickness != 0 or poly.has_width):
        raise ValueError("planar zero-width polyline required")
    actual_closed = bool(poly.closed)
    actual = checked_vertices(poly.get_points("xyb"), actual_closed)
    if len(expected) == len(actual):
        coordinate_errors = [math.dist(a[:2], b[:2]) for a, b in zip(expected, actual)]
        bulge_errors = [abs(a[2]-b[2]) for a, b in zip(expected, actual)]
    else:
        coordinate_errors = bulge_errors = None
    matches = (actual_closed == closed and coordinate_errors is not None
               and all(v <= coordinate_tolerance for v in coordinate_errors)
               and all(v <= bulge_tolerance for v in bulge_errors))
    return {"scope": "one_planar_ordered_lwpolyline", "declared_units": units,
            "matches": matches, "expected_closed": closed, "actual_closed": actual_closed,
            "expected_vertices": len(expected), "actual_vertices": len(actual),
            "coordinate_errors": coordinate_errors, "bulge_errors": bulge_errors,
            "coordinate_tolerance": coordinate_tolerance, "bulge_tolerance": bulge_tolerance}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("dxf", type=Path)
    p.add_argument("--handle", required=True)
    p.add_argument("--insunits", required=True, type=int)
    p.add_argument("--closure", required=True, choices=("open", "closed"))
    p.add_argument("--vertex", required=True, action="append", nargs=3, type=float,
                   metavar=("X", "Y", "BULGE"))
    p.add_argument("--coordinate-tolerance", required=True, type=float)
    p.add_argument("--bulge-tolerance", required=True, type=float)
    args = p.parse_args()
    try:
        from ezdxf import DXFError
    except ImportError:
        p.exit(2, "optional ezdxf unavailable\n")
    try:
        result = inspect(args.dxf, args.handle, args.insunits, args.vertex,
                         args.closure == "closed", args.coordinate_tolerance, args.bulge_tolerance)
    except (OSError, ValueError, TypeError, KeyError, DXFError, OverflowError):
        p.exit(2, "polyline review unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
