"""Compare exact CSV identifiers by an independent, unique stable row key."""
import argparse
import csv
import json
import sys
from collections import Counter

def load(path, key, identifier):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        names = next(reader, None)
        if not names or len(set(names)) != len(names) or key not in names or identifier not in names:
            raise ValueError(f"{path}: missing or duplicate headers")
        ki, ii = names.index(key), names.index(identifier)
        result = {}
        for row in reader:
            if len(row) != len(names):
                raise ValueError(f"{path}: malformed row ending on line {reader.line_num}")
            k = row[ki]
            if not k.strip() or k in result:
                raise ValueError(f"{path}: blank or duplicate stable key on line {reader.line_num}")
            result[k] = row[ii]
        return result

def audit(a, b, *, allow_repeated_ids=False):
    if not a and not b:
        raise ValueError("both files contain no data rows")
    counts_a = Counter(v for v in a.values() if v.strip())
    counts_b = Counter(v for v in b.values() if v.strip())
    rows = []
    for k in sorted(a.keys() | b.keys()):
        old, new = a.get(k), b.get(k)
        flags = []
        if old is None:
            flags.append("new_row")
        elif new is None:
            flags.append("missing_row")
        elif old != new:
            flags.append("changed_id")
        if (old is not None and not old.strip()) or (new is not None and not new.strip()):
            flags.append("blank_id")
        if not allow_repeated_ids and old and counts_a[old] > 1:
            flags.append("duplicate_source_id")
        if not allow_repeated_ids and new and counts_b[new] > 1:
            flags.append("duplicate_destination_id")
        rows.append({"key": k, "before": old, "after": new, "flags": flags})
    return {"rows": rows, "review_count": sum(bool(r["flags"]) for r in rows)}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--key", required=True)
    p.add_argument("--id", required=True, dest="identifier")
    p.add_argument("--allow-repeated-ids", action="store_true",
                   help="Relax identifier uniqueness, not stable row-key uniqueness.")
    args = p.parse_args()
    try:
        if args.key == args.identifier:
            raise ValueError("row key must be independent of the identifier column")
        receipt = audit(load(args.before, args.key, args.identifier),
                        load(args.after, args.key, args.identifier),
                        allow_repeated_ids=args.allow_repeated_ids)
    except (OSError, ValueError, csv.Error) as e:
        print(f"Cannot compare: {e}", file=sys.stderr)
        return 2
    print(json.dumps(receipt, ensure_ascii=True, indent=2))
    return bool(receipt["review_count"])

if __name__ == "__main__":
    sys.exit(main())
