"""Compare literal text and explicit bold/italic run spans in selected XLSX cells."""
import argparse
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

from examples.xlsx_merge_receipt import S, R, P, tag, xml, selected_worksheet
from examples.xlsx_number_format_receipt import coords


def flag(props, name):
    elements = props.findall(tag(S, name)) if props is not None else []
    if len(elements) > 1:
        raise ValueError("ambiguous run flag")
    if not elements:
        return False
    value = elements[0].get("val", "1")
    if value not in ("0", "1", "true", "false"):
        raise ValueError("invalid run flag")
    return value in ("1", "true")


def text_value(node):
    if node.tag != tag(S, "t") or list(node):
        raise ValueError("unsupported text declaration")
    value = node.text or ""
    if len(value) > 32767 or "\r" in value or re.search(r"_x[0-9a-fA-F]{4}_", value):
        raise ValueError("unsupported escaped string")
    return value


def project(container):
    children = list(container)
    if len(children) == 1 and children[0].tag == tag(S, "t"):
        return text_value(children[0]), ()
    if not children or len(children) > 32767:
        raise ValueError("unsupported rich text structure")
    text, spans, position = [], [], 0
    for run in children:
        if run.tag != tag(S, "r"):
            raise ValueError("unsupported rich text child")
        parts = list(run)
        props = None
        if len(parts) == 2 and parts[0].tag == tag(S, "rPr"):
            props, parts = parts[0], parts[1:]
        if len(parts) != 1:
            raise ValueError("unsupported run")
        value = text_value(parts[0])
        flags = (flag(props, "b"), flag(props, "i"))
        end = position + len(value)
        if end > 32767:
            raise ValueError("text exceeds review budget")
        if value and any(flags):
            if spans and spans[-1][1] == position and spans[-1][2:] == flags:
                spans[-1] = (spans[-1][0], end, *flags)
            else:
                spans.append((position, end, *flags))
        text.append(value)
        position = end
    return "".join(text), tuple(spans)


def shared_strings(archive):
    rels = xml(archive, "xl/_rels/workbook.xml.rels")
    found = [el for el in rels.findall(tag(P, "Relationship"))
             if el.get("Type") == R + "/sharedStrings"]
    if (len(found) != 1 or found[0].get("TargetMode", "Internal") != "Internal"
            or found[0].get("Target") not in ("sharedStrings.xml", "/xl/sharedStrings.xml")):
        raise ValueError("unsupported shared string relationship")
    strings = xml(archive, "xl/sharedStrings.xml")
    entries = list(strings)
    if strings.tag != tag(S, "sst") or any(el.tag != tag(S, "si") for el in entries):
        raise ValueError("unsupported shared string table")
    return entries


def observe(path, sheet, cells):
    selected = coords(cells)
    page = selected_worksheet(path, sheet)
    result = {}
    with ZipFile(path) as archive:
        strings = None
        for cell in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
            address = cell.get("r")
            if address not in selected:
                continue
            if address in result or cell.find(tag(S, "f")) is not None:
                raise ValueError("duplicate or formula cell")
            kind = cell.get("t")
            if kind == "inlineStr":
                nodes = cell.findall(tag(S, "is"))
                if len(nodes) != 1 or cell.find(tag(S, "v")) is not None:
                    raise ValueError("invalid inline string")
                container = nodes[0]
            elif kind == "s":
                nodes = cell.findall(tag(S, "v"))
                if (len(nodes) != 1 or cell.find(tag(S, "is")) is not None
                        or not re.fullmatch(r"0|[1-9][0-9]{0,6}", nodes[0].text or "")):
                    raise ValueError("invalid shared string index")
                if strings is None:
                    strings = shared_strings(archive)
                index = int(nodes[0].text)
                if index >= len(strings):
                    raise ValueError("shared string unavailable")
                container = strings[index]
            else:
                raise ValueError("selected cell not a literal string")
            result[address] = project(container)
    if set(result) != selected:
        raise ValueError("selected cell unavailable")
    return result


def compare(approved, delivered, sheet, cells, pin):
    from examples.xlsx_declaration_receipt import snapshot
    if not isinstance(pin, str) or not re.fullmatch("[0-9a-f]{64}", pin):
        raise ValueError("approved digest required")
    with tempfile.TemporaryDirectory(prefix="xlsx-rich-emphasis-") as tmp:
        a, b = Path(tmp)/"approved.xlsx", Path(tmp)/"delivered.xlsx"
        da = snapshot(approved, a)
        if da != pin:
            raise ValueError("approved digest mismatch")
        db = snapshot(delivered, b)
        x, y = observe(a, sheet, cells), observe(b, sheet, cells)
    changed = []
    for k in sorted(x):
        fields = [name for name, old, new in zip(("literal_text", "explicit_emphasis_spans"), x[k], y[k])
                  if old != new]
        if fields:
            changed.append({"cell": k, "fields": fields})
    return {"scope": "selected_literal_text_and_explicit_true_bold_italic_run_spans",
            "matches": not changed, "selected_cells": len(x), "changed": changed,
            "approved_sha256": da, "delivered_sha256": db}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("delivered", type=Path)
    p.add_argument("--sheet", required=True)
    p.add_argument("--cell", action="append", required=True)
    p.add_argument("--require-approved-sha256", required=True)
    a = p.parse_args()
    try:
        r = compare(a.approved, a.delivered, a.sheet, a.cell, a.require_approved_sha256)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, BadZipFile, ET.ParseError):
        p.exit(2, "literal rich emphasis evidence unavailable\n")
    print(json.dumps(r, sort_keys=True))
    return int(not r["matches"])


if __name__ == "__main__":
    raise SystemExit(main())
