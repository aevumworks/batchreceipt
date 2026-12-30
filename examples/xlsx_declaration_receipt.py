"""Compose explicitly selected XLSX declaration checks on fixed local snapshots."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
import stat
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples import xlsx_merge_receipt, xlsx_validation_receipt, xlsx_print_scope_receipt, xlsx_navigation_receipt, xlsx_filter_receipt, xlsx_named_reference_receipt, xlsx_table_binding_receipt, xlsx_note_receipt, xlsx_number_format_receipt, xlsx_chart_binding_receipt, xlsx_chart_display_receipt, xlsx_protection_receipt, xlsx_conditional_rule_receipt, xlsx_calculation_policy_receipt

CHECKS = {
    "merged-ranges": xlsx_merge_receipt.compare,
    "validation": xlsx_validation_receipt.compare,
    "print-scope": xlsx_print_scope_receipt.compare,
    "navigation": xlsx_navigation_receipt.compare,
    "autofilter": xlsx_filter_receipt.compare,
    "named-reference": xlsx_named_reference_receipt.compare,
    "table-binding": xlsx_table_binding_receipt.compare,
    "legacy-note": xlsx_note_receipt.compare,
    "number-format": xlsx_number_format_receipt.compare_snapshots,
    "chart-binding": xlsx_chart_binding_receipt.compare,
    "chart-display": xlsx_chart_display_receipt.compare_snapshots,
    "edit-policy": xlsx_protection_receipt.compare_snapshots,
    "conditional-rule": xlsx_conditional_rule_receipt.compare,
    "calculation-policy": xlsx_calculation_policy_receipt.compare,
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


def compare(approved, delivered, sheet, checks, *, normalize_filter_defaults=False, name=None, table=None, approved_sha256=None, note_range=None, format_cells=None, policy_cells=None):
    if not checks or len(checks) != len(set(checks)) or set(checks) - CHECKS.keys() or (set(checks) - {"navigation","calculation-policy"} and not sheet):
        raise ValueError("select each requested declaration check exactly once")
    if normalize_filter_defaults and "autofilter" not in checks:
        raise ValueError("filter defaults require the autofilter check")
    if "named-reference" in checks:
        if not isinstance(name,str) or not xlsx_named_reference_receipt.NAME.fullmatch(name) or name.lower().startswith("_xlnm."):
            raise ValueError("named-reference requires one ordinary ASCII name")
    elif name is not None:
        raise ValueError("name requires the selected named-reference check")
    if "table-binding" in checks:
        if not isinstance(table,str) or not xlsx_named_reference_receipt.NAME.fullmatch(table):
            raise ValueError("table-binding requires one ordinary ASCII table name")
    elif table is not None:
        raise ValueError("table requires the selected table-binding check")
    if "legacy-note" in checks:
        if not isinstance(note_range,str) or not note_range or approved_sha256 is None:
            raise ValueError("legacy-note requires an explicit range and independent approved digest")
    elif note_range is not None:
        raise ValueError("note range requires the legacy-note check")
    if "number-format" in checks:
        if approved_sha256 is None or not isinstance(format_cells,list):
            raise ValueError("number-format requires selected cells and an independent approved digest")
        xlsx_number_format_receipt.coords(format_cells)
    elif format_cells is not None:
        raise ValueError("format cells require the number-format check")
    if "edit-policy" in checks:
        if approved_sha256 is None or not isinstance(policy_cells,list):
            raise ValueError("edit-policy requires selected cells and an independent approved digest")
        xlsx_number_format_receipt.coords(policy_cells)
    elif policy_cells is not None:
        raise ValueError("policy cells require the edit-policy check")
    if "conditional-rule" in checks and approved_sha256 is None:
        raise ValueError("conditional-rule requires an independent approved digest")
    if "calculation-policy" in checks and approved_sha256 is None:
        raise ValueError("calculation-policy requires an independent approved digest")
    if {"chart-binding","chart-display"} & set(checks) and approved_sha256 is None:
        raise ValueError("chart review requires an independent approved digest")
    if approved_sha256 is not None and (not isinstance(approved_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",approved_sha256)):
        raise ValueError("invalid approved digest")
    with tempfile.TemporaryDirectory(prefix="xlsx-declarations-") as tmp:
        root = Path(tmp)
        a, b = root / "approved.xlsx", root / "delivered.xlsx"
        approved_digest=snapshot(approved,a)
        if approved_sha256 is not None and approved_digest!=approved_sha256:
            raise ValueError("approved workbook SHA-256 mismatch")
        digests = [approved_digest, snapshot(delivered, b)]
        results = {}
        for check in checks:
            try:
                if check in {"navigation","calculation-policy"}:
                    detail = CHECKS[check](a, b)
                elif check == "autofilter":
                    detail = CHECKS[check](a, b, sheet, normalize_defaults=normalize_filter_defaults)
                elif check == "named-reference":
                    detail = CHECKS[check](a, b, sheet, name)
                elif check == "table-binding":
                    detail = CHECKS[check](a, b, sheet, table)
                elif check == "number-format":
                    detail = CHECKS[check](a, b, sheet, format_cells)
                elif check == "edit-policy":
                    detail = CHECKS[check](a, b, sheet, policy_cells)
                elif check == "legacy-note":
                    try:
                        detail = CHECKS[check](xlsx_note_receipt.read(a), xlsx_note_receipt.read(b),
                                               sheet, note_range, approved_digest)
                    except Exception:
                        # Optional decoder unavailable, unsupported note form,
                        # or unqualified input: retain other check outcomes.
                        results[check] = {"status": "unavailable"}
                        continue
                else:
                    detail = CHECKS[check](a, b, sheet)
            except UNAVAILABLE:
                results[check] = {"status": "unavailable"}
            else:
                results[check] = {"status": "match" if detail["matches"] else "different",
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
    p.add_argument("--name", action="append", help="one explicit ordinary ASCII defined name for named-reference")
    p.add_argument("--table",action="append",help="one explicit ordinary ASCII table name for table-binding")
    p.add_argument("--require-approved-sha256",help="independently retained exact approved workbook bytes")
    p.add_argument("--note-range",help="finite selected A1 range for legacy-note")
    p.add_argument("--format-cell",action="append",help="selected literal numeric cell for number-format")
    p.add_argument("--policy-cell",action="append",help="selected explicit cell for password-free edit-policy declarations")
    args = p.parse_args(argv)
    if args.name is not None and len(args.name)!=1:
        p.exit(2,"select exactly one named reference\n")
    if args.table is not None and len(args.table)!=1:
        p.exit(2,"select exactly one table binding\n")
    try:
        result, code = compare(args.approved, args.delivered, args.sheet, args.check,
                               normalize_filter_defaults=args.normalize_filter_defaults, name=None if args.name is None else args.name[0],
                               table=None if args.table is None else args.table[0], approved_sha256=args.require_approved_sha256, note_range=args.note_range, format_cells=args.format_cell, policy_cells=args.policy_cell)
    except UNAVAILABLE:
        p.exit(2, "workbook review unavailable or invalid check selection\n")
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
