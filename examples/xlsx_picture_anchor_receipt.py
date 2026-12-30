"""Compare ordered PNG byte identities and explicit one-cell picture anchors in two worksheets."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from examples.xlsx_merge_receipt import S, R, P, tag, xml, selected_worksheet, MAX_FILE
from examples.xlsx_chart_binding_receipt import relationship
from examples.xlsx_declaration_receipt import snapshot

X = "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"


def single(parent, namespace, name):
    nodes = parent.findall(tag(namespace, name))
    if len(nodes) != 1:
        raise ValueError("ambiguous picture declaration")
    return nodes[0]


def number(value, maximum, minimum=0):
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,11}", value):
        raise ValueError("unsupported anchor coordinate")
    n = int(value)
    if not minimum <= n <= maximum:
        raise ValueError("anchor coordinate outside scope")
    return n


def image_digest(z, part, rid):
    p = PurePosixPath(part)
    rels = xml(z, str(p.parent / "_rels" / (p.name + ".rels")))
    if rels.tag != tag(P, "Relationships") or not rid:
        raise ValueError("missing image relationship")
    found = [e for e in rels.findall(tag(P, "Relationship")) if e.get("Id") == rid]
    if (len(found) != 1 or found[0].get("Type") != R + "/image"
            or found[0].get("TargetMode", "Internal") != "Internal"):
        raise ValueError("unsupported image relationship")
    target = found[0].get("Target", "")
    if target.startswith("/xl/media/"):
        target = target[1:]
    elif target.startswith("../media/"):
        target = "xl/" + target[3:]
    if not re.fullmatch(r"xl/media/[A-Za-z0-9_-]+\.png", target):
        raise ValueError("expected embedded PNG")
    info = z.getinfo(target)
    if not 8 <= info.file_size <= MAX_FILE:
        raise ValueError("image exceeds review scope")
    data = z.read(info)
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("PNG declaration mismatch")
    return hashlib.sha256(data).hexdigest()


def observe(path, sheet):
    page, part = selected_worksheet(Path(path), sheet, with_part=True)
    drawings = page.findall(tag(S, "drawing"))
    if not drawings:
        return []
    if len(drawings) != 1:
        raise ValueError("ambiguous sheet drawing")
    with ZipFile(path) as z:
        drawing = relationship(z, part, drawings[0].get(tag(R, "id")), "drawing", "drawings")
        root = xml(z, drawing)
        if root.tag != tag(X, "wsDr") or len(root) > 128:
            raise ValueError("unsupported picture drawing")
        records = []
        for anchor in root:
            if anchor.tag != tag(X, "oneCellAnchor") or [e.tag for e in anchor] != [tag(X, n) for n in ("from", "ext", "pic", "clientData")]:
                raise ValueError("only direct one-cell pictures are supported")
            marker, extent, pic, _ = anchor
            if [e.tag for e in marker] != [tag(X, n) for n in ("col", "colOff", "row", "rowOff")]:
                raise ValueError("unsupported picture origin")
            if set(extent.attrib) != {"cx", "cy"} or list(extent):
                raise ValueError("unsupported picture extent")
            origin = [number(e.text, limit) for e, limit in zip(marker, (16383, 10**10, 1048575, 10**10))]
            size = [number(extent.get(k), 10**10, 1) for k in ("cx", "cy")]
            fill = single(pic, X, "blipFill")
            blip = single(fill, A, "blip")
            if blip.get(tag(R, "link")) is not None:
                raise ValueError("linked pictures unsupported")
            records.append({"origin_col_colOff_row_rowOff": origin, "extent_cx_cy": size,
                            "png_sha256": image_digest(z, drawing, blip.get(tag(R, "embed")))})
    return records


def compare(approved, delivered, approved_sheet, delivered_sheet, pin):
    if not isinstance(pin, str) or not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise ValueError("approved digest required")
    with tempfile.TemporaryDirectory(prefix="xlsx-picture-anchor-") as tmp:
        a, b = Path(tmp)/"approved.xlsx", Path(tmp)/"delivered.xlsx"
        da, db = snapshot(approved, a), snapshot(delivered, b)
        if da != pin:
            raise ValueError("approved digest mismatch")
        x, y = observe(a, approved_sheet), observe(b, delivered_sheet)
        if not x:
            raise ValueError("approved picture roster unavailable")
    return {"scope": "ordered_embedded_png_bytes_and_explicit_one_cell_origins_and_extents",
            "matches": x == y, "reference_count": len(x), "delivery_count": len(y),
            "reference": x, "delivery": y, "approved_sha256": da, "delivered_sha256": db,
            "rendering_checked": False}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path); p.add_argument("delivered", type=Path)
    p.add_argument("--approved-sheet", required=True); p.add_argument("--delivered-sheet", required=True)
    p.add_argument("--require-approved-sha256", required=True)
    a = p.parse_args(argv)
    try:
        r = compare(a.approved, a.delivered, a.approved_sheet, a.delivered_sheet, a.require_approved_sha256)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, BadZipFile, ET.ParseError):
        p.exit(2, "picture anchor evidence unavailable\n")
    print(json.dumps(r, sort_keys=True))
    return int(not r["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
