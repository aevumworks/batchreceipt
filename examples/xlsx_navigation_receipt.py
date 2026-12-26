"""Compare stored XLSX sheet names, visibility, order and active-tab declaration."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from examples.xlsx_merge_receipt import S, MAX_FILE, MAX_EXPANDED, tag, xml


def read(path):
    path = Path(path)
    if not path.is_file() or path.stat().st_size > MAX_FILE:
        raise ValueError("expected small trusted workbook")
    with ZipFile(path) as archive:
        info = archive.infolist()
        if (len(info) > 1000 or len({i.filename for i in info}) != len(info)
                or sum(i.file_size for i in info) > MAX_EXPANDED):
            raise ValueError("ambiguous or oversized workbook")
        book = xml(archive, "xl/workbook.xml")
    if book.tag != tag(S, "workbook"):
        raise ValueError("unsupported workbook namespace")
    containers = book.findall(tag(S, "sheets"))
    views = book.findall(tag(S, "bookViews"))
    if len(containers) != 1 or len(views) != 1 or len(views[0]) != 1 or views[0][0].tag != tag(S, "workbookView"):
        raise ValueError("one sheet list and one workbook view required")
    names, states, folded = [], {}, set()
    for el in containers[0]:
        name, state = el.get("name"), el.get("state", "visible")
        if (el.tag != tag(S, "sheet") or not name or name.casefold() in folded or len(names) >= 1000
                or state not in {"visible", "hidden", "veryHidden"}):
            raise ValueError("ambiguous sheet declaration")
        names.append(name); states[name] = state; folded.add(name.casefold())
    index = views[0][0].get("activeTab", "0")
    if not re.fullmatch(r"0|[1-9][0-9]{0,6}", index) or not 0 <= int(index) < len(names):
        raise ValueError("invalid active tab")
    active = names[int(index)]
    if states[active] != "visible":
        raise ValueError("active tab is not visible")
    return {"order": names, "visibility": states, "active_sheet": active}


def compare(approved, delivered):
    a, b = read(approved), read(delivered)
    return {"scope": "stored_workbook_navigation_declarations", "matches": a == b,
            "reference": a, "delivery": b,
            "different": sorted(k for k in a if a[k] != b[k])}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("delivered", type=Path)
    a = p.parse_args(argv)
    try:
        r = compare(a.approved, a.delivered)
    except (OSError, ValueError, KeyError, RuntimeError, TypeError, BadZipFile, ET.ParseError):
        p.exit(2, "workbook navigation review unavailable\n")
    print(json.dumps(r, sort_keys=True))
    return int(not r["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
