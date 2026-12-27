"""Compose explicitly selected XLSX declaration checks on fixed local snapshots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples import xlsx_merge_receipt, xlsx_validation_receipt, xlsx_print_scope_receipt, xlsx_navigation_receipt, xlsx_filter_receipt

CHECKS = {
    "merged-ranges": xlsx_merge_receipt.compare,
    "validation": xlsx_validation_receipt.compare,
    "print-scope": xlsx_print_scope_receipt.compare,
    "navigation": xlsx_navigation_receipt.compare,
    "autofilter": xlsx_filter_receipt.compare,
}
UNAVAILABLE = (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile, ET.ParseError)


def snapshot(path, destination):
    limit = xlsx_merge_receipt.MAX_FILE
    path = Path(path)
    if not path.is_file():
        raise ValueError("expected regular workbook")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_size > limit:
            raise ValueError("expected small regular workbook")
        data = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    if (len(data) != before.st_size or len(data) > limit
            or (after.st_size, after.st_mtime_ns, after.st_ctime_ns)
            != (before.st_size, before.st_mtime_ns, before.st_ctime_ns)):
        raise ValueError("workbook snapshot unavailable")
    destination.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def compare(approved, delivered, sheet, checks, *, normalize_filter_defaults=False):
    if not checks or len(checks) != len(set(checks)) or set(checks) - CHECKS.keys() or (set(checks) - {"navigation"} and not sheet):
        raise ValueError("select each requested declaration check exactly once")
    if normalize_filter_defaults and "autofilter" not in checks:
        raise ValueError("filter defaults require the autofilter check")
    with tempfile.TemporaryDirectory(prefix="xlsx-declarations-") as tmp:
        root = Path(tmp)
        a, b = root / "approved.xlsx", root / "delivered.xlsx"
        digests = [snapshot(approved, a), snapshot(delivered, b)]
        results = {}
        for name in checks:
            try:
                if name == "navigation":
                    detail = CHECKS[name](a, b)
                elif name == "autofilter":
                    detail = CHECKS[name](a, b, sheet, normalize_defaults=normalize_filter_defaults)
                else:
                    detail = CHECKS[name](a, b, sheet)
            except UNAVAILABLE:
                results[name] = {"status": "unavailable"}
            else:
                results[name] = {"status": "match" if detail["matches"] else "different",
                                 "detail": detail}
    statuses = {v["status"] for v in results.values()}
    exit_code = 2 if "unavailable" in statuses else int("different" in statuses)
    return {"scope": "explicit_selected_xlsx_declaration_checks",
            "matches": None if exit_code == 2 else exit_code == 0,
            "review": "unavailable" if exit_code == 2 else "different" if exit_code else "match",
            "approved_sha256": digests[0], "delivered_sha256": digests[1],
            "checks": results, "not_checked": sorted(CHECKS.keys() - results.keys())}, exit_code


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("delivered", type=Path)
    p.add_argument("--sheet", help="required for selected-sheet checks")
    p.add_argument("--check", action="append", required=True, choices=CHECKS)
    p.add_argument("--normalize-filter-defaults", action="store_true",
                   help="apply scoped schema defaults only to the explicitly selected autofilter check")
    args = p.parse_args(argv)
    try:
        result, code = compare(args.approved, args.delivered, args.sheet, args.check,
                               normalize_filter_defaults=args.normalize_filter_defaults)
    except UNAVAILABLE:
        p.exit(2, "workbook review unavailable or invalid check selection\n")
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
