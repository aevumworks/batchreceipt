"""Audit monthly CSV membership under explicit or uncertain date conventions."""
import argparse
import csv
import datetime as dt
import json
import re
import sys


def parse_date(raw, convention):
    if m := re.fullmatch(r"([0-9]{4})-([0-9]{2})-([0-9]{2})", raw):
        y, month, day = map(int, m.groups())
    elif m := re.fullmatch(r"([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})", raw):
        a, b, y = map(int, m.groups())
        month, day = (b, a) if convention == "DMY" else (a, b)
    else:
        return None
    if not 1900 <= y <= 9999:
        return None
    try:
        return dt.date(y, month, day)
    except ValueError:
        return None


def receipt(rows, year, month, convention="auto", *, allow_empty=False):
    if not 1900 <= year <= 9999 or not 1 <= month <= 12:
        raise ValueError("invalid target month")
    if (not rows and not allow_empty) or any(not key.strip() for key in rows):
        raise ValueError("no data rows or blank row key")
    policies = ("DMY", "MDY") if convention == "auto" else (convention,)
    if any(p not in ("DMY", "MDY") for p in policies):
        raise ValueError("unsupported convention")
    blanks = sorted(key for key, raw in rows.items() if not raw.strip())
    known = {key: raw for key, raw in rows.items() if raw.strip()}
    alternatives = []
    for policy in policies:
        parsed = {key: parse_date(raw, policy) for key, raw in known.items()}
        alternatives.append({
            "convention": policy,
            "invalid": sorted(key for key, value in parsed.items() if value is None),
            "members": sorted(key for key, value in parsed.items()
                              if value is not None and (value.year, value.month) == (year, month)),
        })
    viable = [a for a in alternatives if not a["invalid"]]
    result = {"target_month": f"{year:04d}-{month:02d}", "alternatives": alternatives, "blanks": blanks}
    if not viable:
        return dict(result, status="no_consistent_convention")
    sets = [set(a["members"]) for a in viable]
    certain = set.intersection(*sets)
    possible = set.union(*sets)
    ambiguous = possible - certain
    return dict(result, status="review" if blanks or ambiguous else "determined",
                certain=sorted(certain), ambiguous=sorted(ambiguous),
                min=min(map(len, sets)), max=max(map(len, sets)) + len(blanks))



def compare_reports(left, right, *, same_convention=False):
    """Exact disagreement bounds conditional on policies and independent blanks."""
    if left["target_month"] != right["target_month"]:
        raise ValueError("reports must target the same month")
    if any(r["status"] == "no_consistent_convention" for r in (left, right)):
        return {"status": "invalid"}
    scenarios = []
    for a in left["alternatives"]:
        for b in right["alternatives"]:
            if a["invalid"] or b["invalid"]:
                continue
            if same_convention and a["convention"] != b["convention"]:
                continue
            am, bm = set(a["members"]), set(b["members"])
            unknown = set(left["blanks"]) | set(right["blanks"])
            disagreement = am ^ bm
            certain, possible = disagreement - unknown, disagreement | unknown
            scenarios.append({
                "left": a["convention"], "right": b["convention"],
                "certain": sorted(certain), "possible": sorted(possible),
                "min": len(certain), "max": len(possible),
            })
    if not scenarios:
        return {"status": "no_shared_convention"}
    certain = set.intersection(*(set(s["certain"]) for s in scenarios))
    possible = set.union(*(set(s["possible"]) for s in scenarios))
    return {"status": "review" if possible else "same_month_membership",
            "scenarios": scenarios, "certain": sorted(certain), "possible": sorted(possible),
            "min": min(s["min"] for s in scenarios), "max": max(s["max"] for s in scenarios)}

def read_rows(path, key, column):
    if key == column:
        raise ValueError("key must differ from date column")
    result = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        names = next(reader, None)
        if not names or len(set(names)) != len(names) or key not in names or column not in names:
            raise ValueError("missing or duplicate headers")
        ki, di = names.index(key), names.index(column)
        for row in reader:
            if len(row) != len(names):
                raise ValueError(f"malformed row ending at line {reader.line_num}")
            k = row[ki]
            if not k.strip() or k in result:
                raise ValueError(f"blank or duplicate stable key at line {reader.line_num}")
            result[k] = row[di]
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv")
    p.add_argument("--after", help="Optional second CSV for month membership comparison")
    p.add_argument("--after-key", help="Defaults to --key")
    p.add_argument("--after-date", help="Defaults to --date")
    p.add_argument("--same-convention", action="store_true", help="Use only if both sources share a date convention")
    p.add_argument("--after-convention", choices=["auto", "DMY", "MDY"], default=None)
    p.add_argument("--key", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--month", required=True, help="YYYY-MM")
    p.add_argument("--convention", choices=["auto", "DMY", "MDY"], default="auto")
    args = p.parse_args()
    try:
        m = re.fullmatch(r"([0-9]{4})-([0-9]{2})", args.month)
        if not m:
            raise ValueError("target month must be YYYY-MM")
        year, month = map(int, m.groups())
        first = read_rows(args.csv, args.key, args.date)
        if args.after:
            second = read_rows(args.after, args.after_key or args.key, args.after_date or args.date)
            if not first and not second:
                raise ValueError("both files contain no data rows")
            left = receipt(first, year, month, args.convention, allow_empty=True)
            right = receipt(second, year, month, args.after_convention or "auto", allow_empty=True)
            result = compare_reports(left, right, same_convention=args.same_convention)
            result.update(target_month=left["target_month"], left_report=left, right_report=right)
        else:
            if args.after_key or args.after_date or args.same_convention or args.after_convention:
                raise ValueError("comparison options require --after")
            result = receipt(first, year, month, args.convention)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Cannot audit: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return {"determined": 0, "same_month_membership": 0, "review": 1,
            "no_consistent_convention": 2, "invalid": 2, "no_shared_convention": 2}[result["status"]]


if __name__ == "__main__":
    sys.exit(main())

