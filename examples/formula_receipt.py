"""Check cached values of explicitly selected, simple integer SUM formulas."""
import argparse
import json
import math
import re
import sys
from pathlib import Path
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet.worksheet import Worksheet

MAX_ABS_TOTAL = 999_999_999_999_999
MAX_REFERENCES = 10_000
CELL = r"\$?[A-Z]{1,3}\$?[1-9][0-9]{0,6}"
SUM = re.compile(rf"=SUM\(\s*({CELL})\s*:\s*({CELL})\s*\)\Z", re.I)


def inspect_sum(formulas, cached, address):
    f, c = formulas[address], cached[address]
    value = c.value
    result = {"sheet": formulas.title, "cell": f.coordinate,
              "status": "unsupported", "expected": None, "cached": None}
    if value is None or type(value) in (int, str, bool):
        result["cached"] = value
    elif type(value) is float and math.isfinite(value):
        result["cached"] = value
    else:
        result["cached_type"] = type(value).__name__
    match = SUM.fullmatch(f.value) if f.data_type == "f" and isinstance(f.value, str) else None
    if not match:
        return dict(result, reason="only a same-sheet SUM of a single rectangular range is supported")
    left, top, right, bottom = range_boundaries(":".join(match.groups()).replace("$", "").upper())
    if not (1 <= left <= right <= 16384 and 1 <= top <= bottom <= 1048576):
        return dict(result, reason="range is reversed or outside worksheet limits")
    if (right-left+1)*(bottom-top+1) > MAX_REFERENCES:
        return dict(result, reason="reference count exceeds budget")
    if left <= f.column <= right and top <= f.row <= bottom:
        return dict(result, reason="circular range")
    total = magnitude = 0
    for row in formulas.iter_rows(min_row=top, max_row=bottom, min_col=left, max_col=right):
        for cell in row:
            v = cell.value
            if cell.data_type != "n" or type(v) not in (int, float) or (
                type(v) is float and (not math.isfinite(v) or not v.is_integer())
            ):
                return dict(result, reason=f"nonliteral or noninteger reference at {cell.coordinate}")
            v = int(v)
            magnitude += abs(v)
            if magnitude > MAX_ABS_TOTAL:
                return dict(result, reason="exact-integer magnitude budget exceeded")
            total += v
    result["expected"] = total
    if value is None:
        result["status"] = "missing_or_empty_cache"
    elif c.data_type != "n" or type(value) not in (int, float) or (type(value) is float and not math.isfinite(value)):
        result["status"] = "nonnumeric_cache"
    else:
        result["status"] = "matches" if value == total else "mismatch"
    return result


def audit(path, sheet, addresses):
    if not addresses or any(not re.fullmatch(CELL, a, re.I) for a in addresses):
        raise ValueError("provide one or more individual cell addresses")
    addresses = [a.replace("$", "").upper() for a in addresses]
    if len(set(addresses)) != len(addresses):
        raise ValueError("duplicate target cell")
    for a in addresses:
        col, row, _, _ = range_boundaries(a)
        if col > 16384 or row > 1048576:
            raise ValueError("target cell is outside worksheet limits")
    formulas = load_workbook(path, data_only=False, keep_links=False)
    try:
        cached = load_workbook(path, data_only=True, keep_links=False)
        try:
            if sheet not in formulas.sheetnames:
                raise ValueError("sheet not found")
            if not isinstance(formulas[sheet], Worksheet):
                raise ValueError("target must be a worksheet")
            return [inspect_sum(formulas[sheet], cached[sheet], cell) for cell in addresses]
        finally:
            cached.close()
    finally:
        formulas.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--sheet", required=True)
    parser.add_argument("--cell", action="append", required=True)
    args = parser.parse_args(argv)
    try:
        results = audit(args.workbook, args.sheet, args.cell)
    except (OSError, ValueError, KeyError, BadZipFile, ParseError, InvalidFileException) as exc:
        parser.error(str(exc))
    print(json.dumps({"scope": "literal_integer_sum_only", "cells": results}, indent=2, ensure_ascii=True))
    return int(any(r["status"] != "matches" for r in results))


if __name__ == "__main__":
    sys.exit(main())
