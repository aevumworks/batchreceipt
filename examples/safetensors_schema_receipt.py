"""Compare one approved and received local safetensors file's tensor schema."""
import argparse
import json
from pathlib import Path
import sys

MAX_HEADER = 8 * 1024 * 1024
MAX_KEYS = 10000


def inspect(path):
    from safetensors import safe_open
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("expected a local ordinary file")
    # Bound native header parsing before opening the mapped tensor file.
    with path.open("rb") as f:
        prefix = f.read(8)
        if len(prefix) != 8 or not 2 <= int.from_bytes(prefix, "little") <= MAX_HEADER:
            raise ValueError("missing or oversized safetensors header")
    with safe_open(str(path), framework="np") as tensors:
        keys = tensors.keys()
        if not 1 <= len(keys) <= MAX_KEYS:
            raise ValueError("expected 1–10000 declared tensors")
        result = {}
        for key in keys:
            view = tensors.get_slice(key)
            result[key] = {"dtype": view.get_dtype(), "shape": list(view.get_shape())}
        return result


def compare(reference, received):
    expected, actual = inspect(reference), inspect(received)
    common = expected.keys() & actual.keys()
    changed = [{"key": k, "expected": expected[k], "received": actual[k]}
               for k in sorted(common) if expected[k] != actual[k]]
    missing, added = sorted(expected.keys()-actual.keys()), sorted(actual.keys()-expected.keys())
    return {"scope": "single_safetensors_schema_only",
            "matches": not (missing or added or changed),
            "expected_count": len(expected), "received_count": len(actual),
            "missing": missing, "added": added, "changed": changed}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference",type=Path)
    p.add_argument("received",type=Path)
    a=p.parse_args()
    try:
        from safetensors import SafetensorError
    except ImportError:
        p.exit(2,"optional safetensors unavailable\n")
    try:
        result=compare(a.reference,a.received)
    except (OSError, ValueError, ImportError, SafetensorError) as exc:
        print(f"safetensors schema review unavailable: {exc}",file=sys.stderr)
        return 2
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0 if result["matches"] else 1


if __name__=="__main__":
    raise SystemExit(main())
