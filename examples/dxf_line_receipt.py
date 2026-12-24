"""Check one explicitly selected modelspace LINE against a known length."""
import argparse
import json
import math
from pathlib import Path
import sys

# Declared international units only; unknown/unitless values are not inferred.
MM_PER_UNIT = {1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}


def compare(raw_length, units, expected_mm, tolerance_mm):
    if (not all(math.isfinite(x) for x in (raw_length, expected_mm, tolerance_mm))
            or raw_length <= 0 or expected_mm <= 0 or tolerance_mm < 0):
        raise ValueError("lengths must be positive finite and tolerance nonnegative finite")
    if type(units) is not int or units not in MM_PER_UNIT:
        raise ValueError("missing, unitless or unsupported INSUNITS")
    observed = raw_length * MM_PER_UNIT[units]
    if not math.isfinite(observed):
        raise ValueError("converted length out of range")
    difference = abs(observed - expected_mm)
    return {"matched": difference <= tolerance_mm, "insunits": units,
            "raw_length": raw_length, "observed_mm": observed,
            "expected_mm": expected_mm, "tolerance_mm": tolerance_mm,
            "difference_mm": difference}


def inspect(path, handle, expected_mm, tolerance_mm):
    import ezdxf
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("expected a regular DXF file within the byte budget")
    doc = ezdxf.readfile(path)
    units = doc.header.get("$INSUNITS", None)
    candidates = [e for e in doc.modelspace().query("LINE") if e.dxf.handle == handle]
    if len(candidates) != 1:
        raise ValueError("handle does not identify exactly one direct modelspace LINE")
    entity = candidates[0]
    raw_length = math.dist(tuple(entity.dxf.start), tuple(entity.dxf.end))
    return compare(raw_length, units, expected_mm, tolerance_mm)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dxf", type=Path)
    parser.add_argument("--handle", required=True)
    parser.add_argument("--expected-mm", required=True, type=float)
    parser.add_argument("--tolerance-mm", required=True, type=float)
    args = parser.parse_args(argv)
    try:
        import ezdxf
    except ImportError:
        print("optional ezdxf dependency is not installed", file=sys.stderr)
        return 2
    try:
        report = inspect(args.dxf, args.handle, args.expected_mm, args.tolerance_mm)
    except (OSError, ValueError, ezdxf.DXFError) as exc:
        print(f"comparison unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
