"""Check literal nested XHTML anchors in a trusted local EPUB, without extraction."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

NS = "{http://www.w3.org/1999/xhtml}"
MAX_DOCUMENT = 2 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024


def document(raw):
    if len(raw) > MAX_DOCUMENT:
        raise ValueError("XHTML document budget")
    text = raw.decode("utf-8", "strict")
    # Only the standard empty HTML doctype is supported; no entity declarations.
    stripped = re.sub(r"<!DOCTYPE\s+html\s*>", "", text, count=1)
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", stripped, re.I):
        raise ValueError("unsupported document declaration")
    root = ET.fromstring(stripped)
    if root.tag != NS + "html":
        raise ValueError("expected XHTML namespace")
    nodes = [(root, 0)]
    anchors = conflicts = count = 0
    while nodes:
        node, depth = nodes.pop()
        count += 1
        if count > 50000:
            raise ValueError("XHTML node budget")
        if node.tag == NS + "a":
            anchors += 1
            conflicts += depth > 0
            depth += 1
        nodes.extend((child, depth) for child in node)
    return {"anchors": anchors, "nested_anchors": conflicts}


def inspect_epub(path):
    with ZipFile(path) as archive:
        members = archive.infolist()
        if len(members) > 5000 or len({m.filename for m in members}) != len(members):
            raise ValueError("unsupported ZIP member roster")
        if any(m.filename.lower().endswith((".html", ".htm")) for m in members):
            raise ValueError("non-XHTML HTML member outside scope")
        selected = [m for m in members if m.filename.lower().endswith(".xhtml")]
        if not selected or sum(m.file_size for m in selected) > MAX_TOTAL:
            raise ValueError("XHTML roster or budget")
        reports = []
        for m in selected:
            if m.file_size > MAX_DOCUMENT:
                raise ValueError("XHTML member budget")
            with archive.open(m) as stream:
                result = document(stream.read(MAX_DOCUMENT + 1))
            reports.append({"member": m.filename, **result})
        return {"matched": all(not r["nested_anchors"] for r in reports),
                "scope": "literal .xhtml members only", "documents": reports,
                "anchors": sum(r["anchors"] for r in reports),
                "nested_anchors": sum(r["nested_anchors"] for r in reports)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("epub", type=Path)
    a = p.parse_args()
    try:
        r = inspect_epub(a.epub)
    except (OSError, ValueError, ET.ParseError, BadZipFile, RuntimeError):
        print(json.dumps({"status": "unavailable"}))
        return 2
    print(json.dumps(r, sort_keys=True))
    return int(not r["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
