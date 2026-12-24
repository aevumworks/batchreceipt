"""Check that CSV identifiers survived as literal text in an XLSX worksheet."""
import argparse
import csv
import json
from pathlib import Path
from zipfile import BadZipFile

from id_receipt import load
from xlsx_text_receipt import LIMIT_COLUMNS, LIMIT_ROWS


def read_xlsx(path, sheet, key, identifier):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    try:
        book = load_workbook(path, read_only=True, data_only=False)
    except InvalidFileException as exc:
        raise ValueError("Unsupported workbook type") from exc
    try:
        page = book[sheet]
        if not page.max_row or not page.max_column or page.max_row > LIMIT_ROWS or page.max_column > LIMIT_COLUMNS:
            raise ValueError("Unsupported worksheet dimensions")
        rows = page.iter_rows()
        names = [cell.value for cell in next(rows)]
        if any(not isinstance(n, str) or not n for n in names) or len(names) != len(set(names)) or not {key, identifier} <= set(names):
            raise ValueError("Expected unique nonempty text headers")
        ki, ii = names.index(key), names.index(identifier)
        result = {}
        for index, row in enumerate(rows, 2):
            if all(cell.value is None for cell in row):
                continue
            k, value = row[ki], row[ii]
            if k.data_type not in ("s", "inlineStr") or not isinstance(k.value, str) or not k.value.strip() or k.value in result:
                raise ValueError("Expected unique nonempty literal row keys")
            # Never coerce a number, date, formula or blank into an identifier.
            literal = value.data_type in ("s", "inlineStr") and isinstance(value.value, str) and bool(value.value.strip())
            result[k.value] = (index, value.value if literal else None)
        return result
    finally:
        book.close()


def compare(source, target):
    if not source or any(not value.strip() for value in source.values()):
        raise ValueError("Expected nonempty source identifiers")
    differences = []
    for index, (key, expected) in enumerate(source.items(), 1):
        if key not in target:
            differences.append({"csv_record": index, "status": "missing_row"})
            continue
        row, actual = target[key]
        if actual != expected:
            differences.append({"csv_record": index, "xlsx_row": row,
                                "status": "not_literal_text" if actual is None else "changed_text"})
    differences.extend({"xlsx_row": row, "status": "extra_row"}
                       for key, (row, _) in target.items() if key not in source)
    return {"schema": 1, "source_rows": len(source), "target_rows": len(target),
            "review_rows": len(differences), "differences": differences}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("xlsx", type=Path)
    p.add_argument("--sheet", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--id", required=True, dest="identifier")
    a = p.parse_args()
    try:
        if a.key == a.identifier:
            raise ValueError("The stable row key must be independent of the ID")
        receipt = compare(load(a.csv, a.key, a.identifier), read_xlsx(a.xlsx, a.sheet, a.key, a.identifier))
    except (OSError, ValueError, KeyError, TypeError, ImportError, BadZipFile, StopIteration, csv.Error) as exc:
        p.exit(2, f"Cannot compare: {type(exc).__name__}\n")
    print(json.dumps(receipt, indent=2))
    return int(bool(receipt["review_rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
