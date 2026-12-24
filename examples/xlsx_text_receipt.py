"""Compare specified literal XLSX text cells with a single plain Markdown table.

This is a local read-only check, not an Excel formatter or Markdown renderer.
"""
import argparse
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile

LIMIT_ROWS = 100_000
LIMIT_COLUMNS = 512


def plain(value):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("Expected nonempty literal text without outer whitespace")
    if not value.isprintable() or any(c in value for c in "|\\`"):
        raise ValueError("Unsupported plain text cell")
    return value


def header_indices(labels, key, columns):
    if len(labels) != len(set(labels)) or any(not label for label in labels):
        raise ValueError("Expected unique nonempty column labels")
    if key in columns or len(columns) != len(set(columns)) or not columns:
        raise ValueError("Specify distinct text columns apart from the row key")
    if not {key, *columns} <= set(labels):
        raise ValueError("Missing required column")
    return labels.index(key), [labels.index(c) for c in columns]


def add_row(records, key, index, values):
    if key in records:
        raise ValueError("Duplicate row key")
    records[key] = (index, values)


def read_xlsx(path, sheet, key, columns):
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
        labels = [plain(cell.value) for cell in next(rows)]
        ki, ci = header_indices(labels, key, columns)
        records = {}
        for index, row in enumerate(rows, 2):
            if all(cell.value is None for cell in row):
                continue
            # Numeric display formats and formulas are deliberately unsupported.
            selected = [row[i] for i in [ki, *ci]]
            if any(cell.data_type not in ("s", "inlineStr") for cell in selected):
                raise ValueError("Required XLSX cells must be stored as literal text")
            k, *values = [plain(cell.value) for cell in selected]
            add_row(records, k, index, values)
        if not records:
            raise ValueError("No source rows")
        return records
    finally:
        book.close()


def split_table_row(line):
    line = line.strip()
    if not line.startswith("|") or not line.endswith("|") or "\\" in line or "`" in line:
        raise ValueError("Expected a plain pipe table with no escaping or code spans")
    return [cell.strip() for cell in line[1:-1].split("|")]


def read_markdown(path, key, columns):
    lines = path.read_text(encoding="utf-8-sig").strip().splitlines()
    if not 2 <= len(lines) <= LIMIT_ROWS + 2:
        raise ValueError("Invalid table size")
    labels = split_table_row(lines[0])
    if len(labels) > LIMIT_COLUMNS:
        raise ValueError("Too many table columns")
    ki, ci = header_indices([plain(v) for v in labels], key, columns)
    separator = split_table_row(lines[1])
    if len(separator) != len(labels) or any(not re.fullmatch(r":?-{3,}:?", v) for v in separator):
        raise ValueError("Invalid table separator")
    records = {}
    for index, line in enumerate(lines[2:], 3):
        cells = split_table_row(line)
        if len(cells) != len(labels):
            raise ValueError("Inconsistent table width")
        k = plain(cells[ki])
        values = [plain(cells[i]) if cells[i] else "" for i in ci]
        add_row(records, k, index, values)
    return records


def compare(source, target, columns):
    differences = []
    for k, (row, expected) in source.items():
        if k not in target:
            differences.append({"xlsx_row": row, "status": "missing_row"})
            continue
        md_row, actual = target[k]
        changed = [c for c, a, b in zip(columns, expected, actual) if a != b]
        if changed:
            differences.append({"xlsx_row": row, "markdown_table_line": md_row,
                                "status": "changed_text", "columns": changed})
    differences.extend({"markdown_table_line": row, "status": "extra_row"}
                       for k, (row, _) in target.items() if k not in source)
    return {"schema": 1, "source_rows": len(source), "target_rows": len(target),
            "review_rows": len(differences), "differences": differences}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("xlsx", type=Path)
    p.add_argument("markdown", type=Path)
    p.add_argument("--sheet", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--text-column", action="append", required=True)
    a = p.parse_args()
    try:
        source = read_xlsx(a.xlsx, a.sheet, a.key, a.text_column)
        target = read_markdown(a.markdown, a.key, a.text_column)
        receipt = compare(source, target, a.text_column)
    except (OSError, ValueError, KeyError, TypeError, ImportError, BadZipFile, StopIteration) as exc:
        p.exit(2, f"Cannot compare: {type(exc).__name__}\n")
    print(json.dumps(receipt, indent=2, ensure_ascii=False))
    return int(bool(receipt["review_rows"]))


if __name__ == "__main__":
    raise SystemExit(main())
