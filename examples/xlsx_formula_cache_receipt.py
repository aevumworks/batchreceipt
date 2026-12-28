"""Check declared ordinary formulas, integer caches and independent literal cells."""
import argparse
import json
import math
from pathlib import Path
import re
from zipfile import BadZipFile


def value_status(value, expected):
    if value is None:
        return "missing"
    if type(value) not in (int,float) or (type(value) is float and not math.isfinite(value)):
        return "unsupported_type"
    return "matched" if value == expected else "different"


def validate_expected(expected):
    if not isinstance(expected, list) or not 1 <= len(expected) <= 128:
        raise ValueError("expected 1–128 cell contracts")
    seen = set()
    for row in expected:
        if not isinstance(row, dict):
            raise ValueError("expected cell contract")
        sheet, cell, formula, value = (row.get(k) for k in ("sheet","cell","formula","value"))
        kind = row.get("kind", "formula")
        if kind not in ("formula","literal","literal-text") or (kind != "formula" and "formula" in row):
            raise ValueError("invalid cell contract kind")
        if (not isinstance(sheet, str) or not sheet or not isinstance(cell, str) or
                not re.fullmatch(r"[A-Z]{1,3}[1-9][0-9]{0,5}",cell) or
                (kind == "formula" and (not isinstance(formula, str) or not formula.startswith("="))) or
                (kind != "literal-text" and (type(value) is not int or abs(value) > 2**53-1)) or
                (kind == "literal-text" and (not isinstance(value,str) or not 1<=len(value)<=32767))):
            raise ValueError("invalid cell, ordinary formula, or safe integer contract")
        letters, digits = re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,5})",cell).groups()
        col=0
        for ch in letters:col=col*26+ord(ch)-64
        if int(digits) > 10000 or col > 16384 or (sheet,cell) in seen:
            raise ValueError("duplicate or out-of-budget cell")
        seen.add((sheet,cell))


def review(path, expected):
    from openpyxl import load_workbook
    if not path.is_file() or path.suffix.lower() != ".xlsx":
        raise ValueError("expected existing XLSX file")
    validate_expected(expected)
    formulas = load_workbook(path, read_only=True, data_only=False, keep_links=False)
    try:
        cached = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            rows = []
            for row in expected:
                sheet, cell = row["sheet"],row["cell"]
                if row.get("kind","formula") == "literal-text":
                    if sheet not in formulas.sheetnames:
                        status = "missing_sheet"
                    else:
                        f = formulas[sheet][cell]
                        status = ("missing" if f.value is None else
                                  "not_literal_text" if f.data_type not in ("s","inlineStr") or not isinstance(f.value,str)
                                  else "matched" if f.value==row["value"] else "different")
                    rows.append({"sheet":sheet,"cell":cell,"literal_text":status})
                    continue
                if row.get("kind","formula") == "literal":
                    if sheet not in formulas.sheetnames:
                        status = "missing_sheet"
                    else:
                        f = formulas[sheet][cell]
                        status = "not_literal" if f.data_type == "f" else value_status(f.value,row["value"])
                    rows.append({"sheet":sheet,"cell":cell,"literal":status})
                    continue
                if sheet not in formulas.sheetnames or sheet not in cached.sheetnames:
                    formula_status, cache_status = "missing_sheet","missing_sheet"
                else:
                    f, v = formulas[sheet][cell], cached[sheet][cell]
                    formula_status = "matched" if f.data_type == "f" and f.value == row["formula"] else "different"
                    cache_status = value_status(v.value,row["value"])
                rows.append({"sheet":sheet,"cell":cell,"formula":formula_status,"cache":cache_status})
        finally:
            cached.close()
    finally:
        formulas.close()
    return {"cells":rows,"matched":all(r["literal_text"]=="matched" if "literal_text" in r else r["literal"] == "matched" if "literal" in r else r["formula"]==r["cache"]=="matched" for r in rows)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workbook", type=Path)
    p.add_argument("expected", type=Path, help="JSON array of independent expected cell contracts")
    a = p.parse_args()
    try:
        if a.expected.stat().st_size > 1024*1024:
            raise ValueError("contract exceeds 1 MiB")
        result = review(a.workbook, json.loads(a.expected.read_text(encoding="utf-8")))
    except (OSError, ValueError, ImportError, KeyError, TypeError, BadZipFile, SyntaxError):
        p.error("could not review workbook or cell contracts")
    print(json.dumps(result, ensure_ascii=True,indent=2))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
