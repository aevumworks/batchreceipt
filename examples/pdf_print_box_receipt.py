"""Compare reader-reported PDF print geometry for an ordered document merge."""
import argparse
from decimal import Decimal, InvalidOperation
import hashlib
import io
import json
from pathlib import Path

MAX_BYTES = 64 * 1024 * 1024
MAX_PAGES = 200
MAX_TOTAL_BYTES = 256 * 1024 * 1024
BOXES = ("mediabox", "cropbox", "trimbox", "bleedbox", "artbox")


def number(value):
    from pypdf.generic import FloatObject, NumberObject
    if not isinstance(value, (FloatObject, NumberObject)):
        raise ValueError("geometry must be a PDF number")
    try:
        result = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("invalid geometry") from exc
    if not result.is_finite() or abs(result) > 10**9:
        raise ValueError("geometry outside numeric budget")
    return result


def snapshot(path):
    with Path(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if not data or len(data) > MAX_BYTES:
        raise ValueError("PDF byte budget exceeded or empty input")
    return data


def geometry(data, budget=MAX_PAGES):
    from pypdf import PdfReader
    from pypdf.generic import NumberObject
    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or not 1 <= len(reader.pages) <= budget:
        raise ValueError("encrypted/empty PDF or page budget exceeded")
    entries = []
    for page in reader.pages:
        values = {}
        for key in BOXES:
            rect = tuple(number(n) for n in getattr(page, key))
            if len(rect) != 4 or rect[0] >= rect[2] or rect[1] >= rect[3]:
                raise ValueError("invalid or inverted page box")
            values[key] = rect
        rotation = number(page.get("/Rotate", NumberObject(0)))
        if rotation % 90 != 0:
            raise ValueError("rotation is not a multiple of 90 degrees")
        units = number(page.get("/UserUnit", NumberObject(1)))
        if units <= 0:
            raise ValueError("nonpositive page unit")
        values["rotation"] = int(rotation) % 360
        values["user_unit"] = units
        entries.append(values)
    return entries


def compare(expected, actual):
    if not expected or not actual:
        raise ValueError("expected and actual page sequences must be nonempty")
    differences = [
        {"page": index, "fields": [key for key in (*BOXES, "rotation", "user_unit")
                                    if before[key] != after[key]]}
        for index, (before, after) in enumerate(zip(expected, actual), 1)
        if before != after
    ]
    return {"expected_pages": len(expected), "actual_pages": len(actual),
            "differences": differences,
            "matched": len(expected) == len(actual) and not differences}


def review(candidate, references):
    expected = []
    hashes = []
    total_bytes = 0
    if not 1 <= len(references) <= MAX_PAGES:
        raise ValueError("invalid reference count")
    for reference in references:
        data = snapshot(reference)
        total_bytes += len(data)
        if total_bytes > MAX_TOTAL_BYTES:
            raise ValueError("aggregate PDF byte budget exceeded")
        hashes.append(hashlib.sha256(data).hexdigest())
        expected.extend(geometry(data, MAX_PAGES-len(expected)))
    data = snapshot(candidate)
    if total_bytes + len(data) > MAX_TOTAL_BYTES:
        raise ValueError("aggregate PDF byte budget exceeded")
    receipt = compare(expected, geometry(data))
    receipt.update(reference_sha256=hashes, candidate_sha256=hashlib.sha256(data).hexdigest())
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("references", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        from pypdf.errors import PyPdfError
    except ImportError:
        parser.error("optional pypdf dependency unavailable")
    try:
        result = review(args.candidate, args.references)
    except (OSError, ValueError, TypeError, KeyError, PyPdfError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
