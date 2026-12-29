"""Compare direct DOCX main-story table row layout declarations, not rendered pages."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

from examples.pptx_slide_sequence_receipt import read, part, MAX_BYTES, MAX_EXPANDED

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def flag(properties, name):
    values = [] if properties is None else properties.findall(W + name)
    if len(values) > 1:
        raise ValueError("ambiguous row declaration")
    if not values:
        return None
    node = values[0]
    value = node.get(W + "val", "true")
    if len(node) or set(node.attrib) - {W + "val"}:
        raise ValueError("unsupported row declaration")
    if value in ("true", "1", "on"):
        return True
    if value in ("false", "0", "off"):
        return False
    raise ValueError("invalid on/off declaration")


def inventory(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("package size")
    with ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) > 10000 or len({n.casefold() for n in names}) != len(names) or sum(i.file_size for i in infos) > MAX_EXPANDED:
            raise ValueError("package inventory")
        root, _ = part(z, "word/document.xml")
        bodies = root.findall(W + "body")
        if root.tag != W + "document" or len(bodies) != 1:
            raise ValueError("unsupported main story")
        tables = bodies[0].findall(W + "tbl")
        if len(tables) != sum(1 for _ in root.iter(W + "tbl")):
            raise ValueError("nested/non-direct tables outside scope")
        rows = {}
        for ti, table in enumerate(tables, 1):
            direct = table.findall(W + "tr")
            if not direct or len(direct) != sum(1 for _ in table.iter(W + "tr")):
                raise ValueError("non-direct or empty table")
            for ri, row in enumerate(direct, 1):
                props = row.findall(W + "trPr")
                if len(props) > 1:
                    raise ValueError("ambiguous row properties")
                cells = row.findall(W + "tc")
                if not cells or len(cells) != sum(1 for _ in row.iter(W + "tc")):
                    raise ValueError("non-direct or empty row")
                # Bind the declaration to ordered cell/paragraph text, not just row count.
                content = [["".join(t.text or "" for t in p.iter(W + "t"))
                            for p in c.iter(W + "p")] for c in cells]
                digest = hashlib.sha256(json.dumps(content, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()
                p = props[0] if props else None
                rows[(ti, ri)] = (digest, flag(p, "tblHeader"), flag(p, "cantSplit"))
                if len(rows) > 20000:
                    raise ValueError("row budget")
        return rows


def compare(approved, delivered, pin):
    if not re.fullmatch(r"[0-9a-f]{64}", pin) or hashlib.sha256(approved).hexdigest() != pin:
        raise ValueError("approved snapshot mismatch")
    a, b = inventory(approved), inventory(delivered)
    changes = []
    for key in sorted(a.keys() | b.keys()):
        if a.get(key) != b.get(key):
            old, new = a.get(key), b.get(key)
            changes.append({"table": key[0], "row": key[1],
                            "row_text_matched": old is not None and new is not None and old[0] == new[0],
                            "approved_header": old[1] if old else None,
                            "delivered_header": new[1] if new else None,
                            "approved_cant_split": old[2] if old else None,
                            "delivered_cant_split": new[2] if new else None})
    return {"matched": a == b, "scope": "direct_main_story_table_rows",
            "approved_sha256": pin, "delivered_sha256": hashlib.sha256(delivered).hexdigest(),
            "approved_rows": len(a), "delivered_rows": len(b),
            "changed_rows": changes, "rendered": False, "effective_styles_resolved": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("approved", type=Path)
    parser.add_argument("delivered", type=Path)
    parser.add_argument("--require-approved-sha256", required=True)
    args = parser.parse_args()
    try:
        result = compare(read(args.approved), read(args.delivered), args.require_approved_sha256)
    except (OSError, ValueError, TypeError, KeyError, BadZipFile, RuntimeError, ET.ParseError):
        parser.exit(2, "selected DOCX table evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
