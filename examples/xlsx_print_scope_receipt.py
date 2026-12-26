"""Compare explicitly stored XLSX print-area and print-title declarations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from examples.xlsx_merge_receipt import S, MAX_FILE, MAX_EXPANDED, tag, xml

NAMES = {"_xlnm.Print_Area": "print_area", "_xlnm.Print_Titles": "print_titles"}


def read(path, sheet):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_FILE or not sheet:
        raise ValueError("expected small trusted workbook and named sheet")
    with ZipFile(path) as archive:
        info = archive.infolist()
        if (len(info) > 1000 or len({i.filename for i in info}) != len(info)
                or sum(i.file_size for i in info) > MAX_EXPANDED):
            raise ValueError("ambiguous or oversized workbook")
        book = xml(archive, "xl/workbook.xml")
    if book.tag != tag(S, "workbook"):
        raise ValueError("unsupported workbook namespace")
    sheets = book.findall(f"{tag(S, 'sheets')}/{tag(S, 'sheet')}")
    indices = [i for i, el in enumerate(sheets) if el.get("name") == sheet]
    if len(indices) != 1 or len({el.get("name") for el in sheets}) != len(sheets):
        raise ValueError("ambiguous or unavailable sheet")
    containers = book.findall(tag(S, "definedNames"))
    if len(containers) > 1:
        raise ValueError("ambiguous defined names")
    result = {}
    if not containers:
        return result
    for element in containers[0]:
        name = element.get("name")
        if name not in NAMES:
            continue
        scope = element.get("localSheetId", "")
        if (element.tag != tag(S, "definedName") or len(scope) > 7
                or not re.fullmatch(r"0|[1-9][0-9]*", scope)
                or not 0 <= int(scope) < len(sheets)):
            raise ValueError("unsupported print declaration scope")
        if int(scope) != indices[0]:
            continue
        value = element.text
        key = NAMES[name]
        if key in result or len(element) or not value or not value.strip():
            raise ValueError("ambiguous or empty print declaration")
        # Compare literal stored declaration plus additional attributes;
        # localSheetId is resolved by name, not compared as a position.
        raw = json.dumps([value, {k: v for k, v in element.attrib.items()
                                 if k not in ("name", "localSheetId")}],
                         sort_keys=True, ensure_ascii=True).encode()
        result[key] = hashlib.sha256(raw).hexdigest()
    return result


def compare(approved, delivered, sheet):
    a, b = read(approved, sheet), read(delivered, sheet)
    if not a:
        raise ValueError("reference has no explicit print declarations")
    return {"scope": "selected_sheet_exact_stored_print_declarations",
            "matches": a == b, "reference": a, "delivery": b,
            "different": sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("delivered", type=Path)
    p.add_argument("--sheet", required=True)
    a = p.parse_args(argv)
    try:
        result = compare(a.approved, a.delivered, a.sheet)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, BadZipFile, ET.ParseError):
        p.exit(2, "print declaration review unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
