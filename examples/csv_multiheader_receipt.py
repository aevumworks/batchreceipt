"""Verify literal two-header CSV delivery with independently pinned source."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

MAX_BYTES = 4 * 1024 * 1024
MAX_CELLS = 500_000


def _read(raw, *, ragged):
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        raise ValueError("CSV byte budget exceeded")
    text = raw.decode("utf-8-sig")
    if "\x00" in text:
        raise ValueError("NUL is not supported")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    top, lower = next(reader, None), next(reader, None)
    if not top or not lower or not 2 <= len(top) <= 1024 or len(lower) != len(top):
        raise ValueError("two equally wide header records required")
    columns = tuple(zip(top[1:], lower[1:]))
    if any(not a.strip() or not b.strip() for a,b in columns) or len(set(columns)) != len(columns):
        raise ValueError("distinct complete two-level headers required")
    # One index field; no inferred index row or implicit index columns.
    if not top[0].strip() or lower[0] != "":
        raise ValueError("explicit single index header required")
    rows = {}
    short = 0
    for row in reader:
        if not row or not row[0].strip() or row[0] in rows:
            raise ValueError("blank or duplicate index")
        if len(row) > len(top) or (not ragged and len(row) != len(top)):
            raise ValueError("unexpected record width")
        if (len(rows)+1)*len(top) > MAX_CELLS:
            raise ValueError("cell budget exceeded")
        # The contract explicitly equates trailing absence with a blank cell.
        short += len(top)-len(row)
        rows[row[0]] = tuple(row[1:] + [""]*(len(top)-len(row)))
    if not rows:
        raise ValueError("at least one data row required")
    return (tuple(top),tuple(lower)),rows,short


def review(source, candidate, source_sha256):
    if not isinstance(source,bytes) or hashlib.sha256(source).hexdigest()!=source_sha256:
        raise ValueError("approved source digest mismatch")
    expected, a, short = _read(source,ragged=True)
    actual, b, _ = _read(candidate,ragged=False)
    same_header = expected == actual
    same_roster = tuple(a) == tuple(b)
    missing = sum(k not in b for k in a)
    extra = sum(k not in a for k in b)
    changed = None
    if same_header:
        changed = sum(x!=y for k in a if k in b for x,y in zip(a[k],b[k]))
    return {"matched":same_header and same_roster and changed==0,
            "header_matches":same_header,"row_roster_matches":same_roster,
            "source_rows":len(a),"candidate_rows":len(b),"source_trailing_absences":short,
            "missing_rows":missing,"extra_rows":extra,"changed_cells":changed}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("candidate",type=Path)
    parser.add_argument("--source-sha256",required=True)
    args=parser.parse_args()
    try:
        def read(path):
            with path.open("rb") as f:
                return f.read(MAX_BYTES+1)
        result=review(read(args.source),read(args.candidate),args.source_sha256)
    except (ValueError,OSError,csv.Error) as exc:
        parser.exit(2,f"Cannot verify: {type(exc).__name__}\n")
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0 if result["matched"] else 1


if __name__=="__main__":
    raise SystemExit(main())
