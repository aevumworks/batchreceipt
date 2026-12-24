"""Check a local ordered pagination trace and exported IDs; no network."""
import argparse
import json
from pathlib import Path

MAX_BYTES = 16 * 1024 * 1024
FIELDS = {"request", "next", "has_more", "ids"}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def read_json(path):
    with path.open("rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("input exceeds local 16 MiB budget")
    return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)


def present(value):
    return isinstance(value, str) and bool(value)


def check(pages, exported):
    if not isinstance(pages, list) or not pages or not isinstance(exported, list):
        raise ValueError("expected nonempty page array and exported ID array")
    if not all(present(item) for item in exported):
        raise ValueError("exported IDs must be nonempty strings")
    for p in pages:
        if (not isinstance(p, dict) or set(p) != FIELDS or type(p["has_more"]) is not bool
                or any(x is not None and not present(x) for x in (p["request"], p["next"]))
                or not isinstance(p["ids"], list) or not all(present(x) for x in p["ids"])):
            raise ValueError("invalid page record; explicit boolean has_more required")
    problems = []
    expected = None
    seen_cursors = set()
    seen_ids = set()
    observed = []
    terminal = False
    for i, page in enumerate(pages, 1):
        request = page["request"]
        if terminal:
            problems.append({"page": i, "reason": "page_after_terminal"})
        if request != expected:
            problems.append({"page": i, "reason": "request_cursor_mismatch"})
        if request in seen_cursors:
            problems.append({"page": i, "reason": "repeated_request_cursor"})
        seen_cursors.add(request)
        for j, item in enumerate(page["ids"], 1):
            if item in seen_ids:
                problems.append({"page": i, "item": j, "reason": "duplicate_observed_id"})
            seen_ids.add(item)
            observed.append(item)
        terminal = not page["has_more"]
        expected = None if terminal else page["next"]
        if not terminal:
            if expected is None:
                problems.append({"page": i, "reason": "continuation_missing_cursor"})
            elif expected in seen_cursors:
                problems.append({"page": i, "reason": "continuation_repeats_cursor"})
    if not terminal:
        problems.append({"page": len(pages), "reason": "trace_ended_before_terminal"})
    mismatches = [i for i,(a,b) in enumerate(zip(observed,exported), 1) if a != b]
    duplicate_export_positions = []
    seen = set()
    for i, item in enumerate(exported, 1):
        if item in seen:
            duplicate_export_positions.append(i)
        seen.add(item)
    return {"pages_observed": len(pages), "observed_items": len(observed),
            "exported_items": len(exported), "last_page_declares_terminal": terminal,
            "trace_problems": problems, "different_export_positions": mismatches,
            "duplicate_export_positions": duplicate_export_positions,
            "matched": not problems and not mismatches and not duplicate_export_positions
                       and len(observed) == len(exported)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    p.add_argument("exported_ids", type=Path)
    a = p.parse_args()
    try:
        result = check(read_json(a.trace), read_json(a.exported_ids))
    except (OSError, ValueError) as e:
        p.exit(2, f"Invalid local pagination receipt: {e}\n")
    print(json.dumps(result, indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
