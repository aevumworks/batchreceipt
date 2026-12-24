"""Audit a one-output-row-per-source-row contract using exact CSV row IDs."""
import argparse
import csv
import json
import sys
from collections import Counter


def read_counts(path, key):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        names = next(reader, None)
        if not names or len(names) != len(set(names)) or key not in names:
            raise ValueError(f"{path}: missing or duplicate headers")
        index = names.index(key)
        counts = Counter()
        for row in reader:
            if len(row) != len(names):
                raise ValueError(f"{path}: malformed row ending on line {reader.line_num}")
            value = row[index]
            if not value.strip():
                raise ValueError(f"{path}: blank row ID on line {reader.line_num}")
            counts[value] += 1
        return counts


def audit(source, output):
    if not source or any(n != 1 for n in source.values()):
        raise ValueError("source must contain data with exactly one row per stable ID")
    missing = sorted(source.keys() - output.keys())
    expanded = {k: output[k] for k in sorted(source.keys() & output.keys()) if output[k] > 1}
    unexpected = {k: output[k] for k in sorted(output.keys() - source.keys())}
    return {
        "source_count": sum(source.values()),
        "output_count": sum(output.values()),
        "missing": missing,
        "expanded": expanded,
        "unexpected": unexpected,
        "missing_rows": len(missing),
        "extra_copies": sum(n - 1 for n in expanded.values()),
        "unexpected_rows": sum(unexpected.values()),
        "review_count": len(missing) + len(expanded) + len(unexpected),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("before")
    p.add_argument("after")
    p.add_argument("--key", required=True, help="Stable source row ID column")
    p.add_argument("--output-key", help="Output column carrying the same source row ID")
    args = p.parse_args()
    try:
        report = audit(read_counts(args.before, args.key),
                       read_counts(args.after, args.output_key or args.key))
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Cannot compare: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return int(bool(report["review_count"]))


if __name__ == "__main__":
    sys.exit(main())
