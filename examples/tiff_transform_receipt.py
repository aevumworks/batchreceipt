"""Check selected TIFF metadata and normalized geometry after a declared transform."""
import argparse
import json
from pathlib import Path
import struct

from examples.tiff_page_metadata_receipt import TIFF, read, sha

FIELDS = {"camera_make": 271, "datetime": 306}


def integer(tiff, tags, tag):
    if tag not in tags:
        return None
    kind, count, _, field = tags[tag]
    if count != 1 or kind not in (3, 4):
        raise ValueError("unsupported integer field")
    return tiff.unpack("H" if kind == 3 else "I", field)[0]


def snapshot(data):
    tiff = TIFF(data)
    tags, following = tiff.ifd(tiff.root)
    if following:
        raise ValueError("single-page classic TIFF only")
    dims = tuple(integer(tiff, tags, key) for key in (256, 257))
    if any(v is None or v <= 0 for v in dims):
        raise ValueError("invalid dimensions")
    orientation = integer(tiff, tags, 274)
    if orientation is not None and orientation not in range(1, 9):
        raise ValueError("invalid orientation")
    fields = {name: tiff.text(tags, key) for name, key in FIELDS.items()}
    return dims, orientation, fields


def review(approved, delivered, pin, width, height):
    if sha(approved) != pin or type(width) is not int or type(height) is not int or min(width, height) <= 0:
        raise ValueError("approved source digest and positive target dimensions required")
    source_dims, source_orientation, source_fields = snapshot(approved)
    if not any(value[0] == "present" for value in source_fields.values()):
        raise ValueError("no selected source metadata")
    dims, orientation, fields = snapshot(delivered)
    differences = [name for name in FIELDS if source_fields[name] != fields[name]]
    if dims != (width, height):
        differences.append("dimensions")
    if orientation not in (None, 1):
        differences.append("orientation")
    return {"matched": not differences, "different_fields": differences,
            "approved_sha256": pin, "delivered_sha256": sha(delivered),
            "source_dimensions": source_dims, "source_orientation": source_orientation,
            "delivered_dimensions": dims, "delivered_orientation": orientation,
            "expected_dimensions": [width, height]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved", type=Path)
    parser.add_argument("delivered", type=Path)
    parser.add_argument("--require-approved-sha256", required=True)
    parser.add_argument("--width", type=int, required=True)
    parser.add_argument("--height", type=int, required=True)
    args = parser.parse_args()
    try:
        result = review(read(args.approved), read(args.delivered),
                        args.require_approved_sha256, args.width, args.height)
    except (ValueError, OSError, UnicodeError, struct.error):
        parser.exit(2, "TIFF transform evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
