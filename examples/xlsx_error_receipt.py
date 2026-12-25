"""Inspect stored XLSX error cells in an explicitly selected worksheet range."""
import argparse
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile
from xml.etree.ElementTree import ParseError

MAX_CELLS = 20_000
MAX_ROW = 100_000
MAX_BYTES = 32 * 1024 * 1024


def bounds(area):
    from openpyxl.utils.cell import range_boundaries
    if not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,5}(?::[A-Z]{1,3}[1-9][0-9]{0,5})?", area):
        raise ValueError("expected a finite uppercase A1 range")
    left, top, right, bottom = range_boundaries(area)
    if not (1 <= left <= right <= 16384 and 1 <= top <= bottom <= MAX_ROW):
        raise ValueError("range outside supported bounds")
    if (right - left + 1) * (bottom - top + 1) > MAX_CELLS:
        raise ValueError("range exceeds cell limit")
    return left, top, right, bottom


def inspect(path, sheet_name, area):
    import openpyxl
    from openpyxl.utils.cell import get_column_letter
    left, top, right, bottom = bounds(area)
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError("expected a regular small trusted workbook")
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        if sheet_name not in book.sheetnames:
            raise ValueError("requested sheet unavailable")
        sheet = book[sheet_name]
        if not hasattr(sheet, "iter_rows"):
            raise ValueError("requested sheet is not a worksheet")
        errors = []
        for row, cells in enumerate(sheet.iter_rows(min_row=top, max_row=bottom,
                                                    min_col=left, max_col=right), top):
            for col, cell in enumerate(cells, left):
                if cell.data_type == "e":
                    errors.append(f"{get_column_letter(col)}{row}")
        return {"matched": not errors, "range": area,
                "error_count": len(errors), "error_cells": errors,
                "scope": "stored error cells only; no recalculation"}
    finally:
        book.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--sheet", required=True)
    parser.add_argument("--range", required=True, dest="area")
    args = parser.parse_args(argv)
    try:
        from openpyxl.utils.exceptions import InvalidFileException
    except ImportError:
        print("optional openpyxl dependency unavailable", file=sys.stderr)
        return 2
    try:
        report = inspect(args.workbook, args.sheet, args.area)
    except (OSError, ValueError, BadZipFile, InvalidFileException, ParseError, KeyError) as exc:
        print(f"comparison unavailable: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0 if report["matched"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
