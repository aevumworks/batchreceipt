"""Compare a CSV's literal row IDs to an explicit XLSX physical-row scope."""
import argparse
import csv
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

MAX_FILE = 8 * 1024 * 1024
MAX_EXPANDED = 64 * 1024 * 1024
MAX_ROWS = 10000


def literal(value):
    if not isinstance(value, str) or not value or len(value) > 256 or not value.isprintable():
        raise ValueError("expected nonempty printable literal IDs")
    return value


def source_ids(path, sheet, column, first, last):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    if (not 1 <= column <= 16384 or not 1 <= first <= last <= 1048576
            or last-first+1 > MAX_ROWS or not path.is_file() or path.stat().st_size > MAX_FILE):
        raise ValueError("unsupported explicit worksheet scope")
    with ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos)>1000 or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("workbook exceeds review budget")
    try:
        book = load_workbook(path, read_only=False, data_only=False, keep_links=False)
    except InvalidFileException as exc:
        raise ValueError("unsupported workbook") from exc
    try:
        page = book[sheet]
        result = {}
        for row in range(first, last+1):
            cell = page.cell(row, column)
            if cell.data_type not in ("s", "inlineStr"):
                raise ValueError("required cell is not literal text")
            key = literal(cell.value)
            if key in result:
                raise ValueError("duplicate workbook ID")
            dimension = page.row_dimensions.get(row)
            result[key] = (row, bool(dimension and dimension.hidden))
        return result
    finally:
        book.close()


def csv_ids(path, column):
    if not path.is_file() or path.stat().st_size>MAX_FILE:
        raise ValueError("CSV exceeds review budget")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        head = next(reader, None)
        if not head or len(head)!=len(set(head)) or column not in head:
            raise ValueError("missing or ambiguous CSV header")
        index = head.index(column)
        result = {}
        for ordinal, row in enumerate(reader, 1):
            if ordinal>MAX_ROWS or len(row)!=len(head):
                raise ValueError("unsupported CSV row count or width")
            key = literal(row[index])
            if key in result:
                raise ValueError("duplicate CSV ID")
            result[key] = ordinal
        return result


def compare(source, delivered, selection):
    if selection not in ("all", "not-hidden"):
        raise ValueError("unsupported row selection")
    expected = {k for k,(r,h) in source.items() if selection=="all" or not h}
    missing = sorted(source[k][0] for k in expected-delivered.keys())
    unexpected = sorted(delivered[k] for k in delivered.keys()-expected)
    included_hidden = sorted(source[k][0] for k in (delivered.keys() & source.keys())-expected)
    return {"selection":selection,"expected_rows":len(expected),"delivered_rows":len(delivered),
            "missing_xlsx_rows":missing,"unexpected_csv_records":unexpected,
            "excluded_hidden_xlsx_rows_delivered":included_hidden,
            "matches": not (missing or unexpected)}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook",type=Path)
    p.add_argument("csv",type=Path)
    p.add_argument("--sheet",required=True)
    p.add_argument("--xlsx-column",required=True,type=int)
    p.add_argument("--first-row",required=True,type=int)
    p.add_argument("--last-row",required=True,type=int)
    p.add_argument("--csv-column",required=True)
    p.add_argument("--selection",required=True,choices=("all","not-hidden"))
    a=p.parse_args(argv)
    try:
        result=compare(source_ids(a.workbook,a.sheet,a.xlsx_column,a.first_row,a.last_row),
                       csv_ids(a.csv,a.csv_column),a.selection)
    except (OSError,ValueError,KeyError,TypeError,ImportError,BadZipFile,csv.Error,SyntaxError,RuntimeError):
        p.exit(2,"unable to verify explicit XLSX row scope\n")
    print(json.dumps(result,indent=2))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
