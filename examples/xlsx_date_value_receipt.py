"""Review explicitly selected stored XLSX date values, with no recalculation."""
import argparse
from datetime import date, datetime, time
import json
from pathlib import Path
import re
import sys

MIN_DATE = date(1904, 1, 2)


def expected_cells(items):
    result = {}
    if not 1 <= len(items) <= 100:
        raise ValueError("declare 1–100 cells")
    for item in items:
        cell, sep, value = item.partition("=")
        if (not sep or not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,4}", cell)
                or cell in result or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
            raise ValueError("expected distinct uppercase coordinates and ISO dates")
        col = 0
        for ch in re.match(r"[A-Z]+", cell)[0]:
            col = col*26+ord(ch)-64
        if col > 16384:
            raise ValueError("cell outside supported columns")
        expected = date.fromisoformat(value)
        if expected < MIN_DATE:
            raise ValueError("early dates outside the supported range")
        result[cell] = expected
    return result


def date_status(value, expected):
    if isinstance(value, datetime):
        if value.tzinfo is not None or value.time() != time(0):
            return "unsupported"
        value = value.date()
    if not isinstance(value, date) or value < MIN_DATE:
        return "unsupported"
    return "matched" if value == expected else "mismatch"


def inspect(path, sheet_name, expected):
    import openpyxl
    from openpyxl.utils.datetime import CALENDAR_WINDOWS_1900, CALENDAR_MAC_1904
    if not path.is_file() or path.stat().st_size > 32*1024*1024:
        raise ValueError("expected a regular small workbook")
    wb = openpyxl.load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        if wb.epoch not in (CALENDAR_WINDOWS_1900, CALENDAR_MAC_1904) or sheet_name not in wb.sheetnames:
            raise ValueError("date system or sheet unavailable")
        sheet = wb[sheet_name]
        result = {}
        for coord, wanted in expected.items():
            cell = sheet[coord]
            result[coord] = "unsupported" if cell.data_type == "f" else date_status(cell.value,wanted)
        return {"matched": all(v == "matched" for v in result.values()),
                "date_system": "1900" if wb.epoch == CALENDAR_WINDOWS_1900 else "1904",
                "cells": result}
    finally:
        wb.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--sheet", required=True)
    parser.add_argument("--expect", action="append", required=True)
    args = parser.parse_args(argv)
    try:
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError:
        print("optional openpyxl dependency unavailable", file=sys.stderr)
        return 2
    from zipfile import BadZipFile
    try:
        report = inspect(args.workbook,args.sheet,expected_cells(args.expect))
    except (OSError, ValueError, BadZipFile, InvalidFileException) as exc:
        print(f"comparison unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
