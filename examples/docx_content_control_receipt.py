"""Check selected plain-text inline DOCX controls, not general document equivalence."""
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


def inventory(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("package size")
    rows = {}
    with ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        names = [i.filename for i in infos]
        if len(names) > 10000 or len({n.casefold() for n in names}) != len(names) or sum(i.file_size for i in infos) > MAX_EXPANDED:
            raise ValueError("package inventory")
        doc, _ = part(z, "word/document.xml")
        if doc.tag != W + "document":
            raise ValueError("main document required")
        parents = {c: p for p in doc.iter() for c in p}
        for node in doc.iter(W + "sdt"):
            if parents.get(node) is None or parents[node].tag != W + "p":
                raise ValueError("unsupported non-inline control")
            if [c.tag for c in node] != [W + "sdtPr", W + "sdtContent"]:
                raise ValueError("unsupported control children")
            props, content = node
            fields = {}
            for prop in props:
                if not prop.tag.startswith(W):
                    raise ValueError("unsupported property namespace")
                name = prop.tag.removeprefix(W)
                if name not in ("id", "tag", "alias", "text") or name in fields or len(prop):
                    raise ValueError("unsupported or ambiguous control property")
                if name == "text":
                    if prop.attrib:
                        raise ValueError("unsupported multiline declaration")
                    fields[name] = True
                else:
                    val = prop.get(W + "val")
                    if val is None or len(prop.attrib) != 1 or len(val) > 4096:
                        raise ValueError("invalid control property")
                    fields[name] = val
            if set(fields) != {"id", "tag", "alias", "text"} or not re.fullmatch(r"-?[0-9]{1,10}", fields["id"]):
                raise ValueError("explicit id/tag/alias/plain text required")
            key = int(fields["id"])
            if key in rows or len(rows) >= 10000:
                raise ValueError("duplicate ID or control budget")
            tokens = []
            for run in content:
                if run.tag != W + "r" or any(c.tag not in (W + "t", W + "rPr") for c in run):
                    raise ValueError("unsupported control content")
                tokens += [t.text or "" for t in run if t.tag == W + "t"]
            text = "".join(tokens)
            rows[key] = (fields["tag"], fields["alias"], text)
    return rows


def compare(approved, delivered, pin):
    if not re.fullmatch(r"[0-9a-f]{64}", pin) or hashlib.sha256(approved).hexdigest() != pin:
        raise ValueError("approved digest mismatch")
    a, b = inventory(approved), inventory(delivered)
    both = a.keys() & b.keys()
    return {"matched": a == b, "approved_controls": len(a), "delivered_controls": len(b),
            "missing_controls": len(a.keys() - b.keys()), "extra_controls": len(b.keys() - a.keys()),
            "changed_declarations": sum(a[k][:2] != b[k][:2] for k in both),
            "changed_literal_text": sum(a[k][2] != b[k][2] for k in both)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("delivered", type=Path)
    p.add_argument("--require-approved-sha256", required=True)
    args = p.parse_args()
    try:
        report = compare(read(args.approved), read(args.delivered), args.require_approved_sha256)
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, BadZipFile, RuntimeError, RecursionError):
        p.exit(2, "selected DOCX content-control evidence unavailable\n")
    print(json.dumps(report, sort_keys=True))
    return int(not report["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
