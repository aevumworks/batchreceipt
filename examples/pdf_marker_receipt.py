"""Bounded known-marker probes for trusted local PDFs; not a sanitization certificate."""
import argparse
import hashlib
import io
import json
import logging
from pathlib import Path
import re
import sys

LIMIT = 16 * 1024 * 1024


def bounded(path, limit):
    with Path(path).open("rb") as f:
        data = f.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("file budget")
    return data


def markers(path):
    return validate_markers(json.loads(bounded(path, 64 * 1024)))


def validate_markers(values):
    if (not isinstance(values, list) or not 1 <= len(values) <= 32
            or any(not isinstance(x, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{4,128}", x) for x in values)
            or len(set(values)) != len(values)):
        raise ValueError("expected unique bounded ASCII marker tokens")
    return values


def probe(path, values):
    """Return marker counts by named channel, never marker strings or text."""
    import pymupdf
    from pypdf import PdfReader

    values = validate_markers(values)
    raw = bounded(path, LIMIT)
    bytes_values = [x.encode("ascii") for x in values]

    def text_hits(docs):
        if len(docs)>4096 or sum(len(s) for s in docs)>LIMIT:
            raise ValueError("text evidence budget")
        return sum(any(x in s for s in docs) for x in values)

    channels = {"raw_literal": sum(x in raw for x in bytes_values)}
    lower = raw.lower()
    channels["raw_contiguous_hex"] = sum(x.hex().encode("ascii") in lower for x in bytes_values)

    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if doc.needs_pass or not 1 <= len(doc) <= 200 or doc.is_repaired:
            raise ValueError("unsupported PDF")
        actual_pages = len(doc)
        texts = [page.get_text() for page in doc]
        if sum(len(s) for s in texts) > LIMIT:
            raise ValueError("page text budget")
        channels["mupdf_page_text"] = text_hits(texts)
        channels["mupdf_metadata"] = text_hits([str(v) for v in doc.metadata.values() if v is not None])
        channels["mupdf_xml_metadata"] = text_hits([doc.get_xml_metadata()])
        annotations = []
        widgets = []
        for page in doc:
            for annotation in page.annots() or []:
                annotations.extend(str(v) for v in annotation.info.values() if v is not None)
            for widget in page.widgets() or []:
                widgets.extend(str(x) for x in (widget.field_name, widget.field_label, widget.field_value)
                               if x is not None)
            if len(annotations)>4096 or len(widgets)>4096:
                raise ValueError("annotation or form budget")
        toc = doc.get_toc()
        channels["mupdf_annotation_strings"] = text_hits(annotations)
        channels["mupdf_form_strings"] = text_hits(widgets)
        channels["mupdf_bookmark_titles"] = text_hits([str(row[1]) for row in toc])
        attachments = doc.embfile_names()
        if len(attachments) > 32:
            raise ValueError("attachment count budget")
        channels["attachment_names"] = text_hits(attachments)
        payloads = []
        total = 0
        for name in attachments:
            info = doc.embfile_info(name)
            declared = info.get("size")
            if type(declared) is not int or not 0 <= declared <= 4 * 1024 * 1024:
                raise ValueError("attachment size unavailable")
            total += declared
            if total > LIMIT:
                raise ValueError("attachment budget")
            payload = doc.embfile_get(name)
            if len(payload) != declared:
                raise ValueError("attachment length mismatch")
            payloads.append(payload)
        channels["attachment_literal_bytes"] = sum(any(x in b for b in payloads) for x in bytes_values)
    reader = PdfReader(io.BytesIO(raw), strict=True)
    if reader.is_encrypted or len(reader.pages) != actual_pages:
        raise ValueError("independent page inventory disagrees")
    other = [page.extract_text() or "" for page in reader.pages]
    if sum(len(s) for s in other) > LIMIT:
        raise ValueError("independent page text budget")
    channels["pypdf_page_text"] = text_hits(other)
    channels["pypdf_metadata"] = text_hits([str(x) for x in (reader.metadata or {}).values()])
    annotations = []
    for page in reader.pages:
        refs = page.get("/Annots", [])
        if hasattr(refs,"get_object"):
            refs = refs.get_object()
        for ref in refs:
            annotation = ref.get_object()
            if annotation.get("/Subtype") != "/Widget":
                annotations.extend(str(annotation.get(k)) for k in ("/Contents","/T","/Subj","/NM")
                                   if annotation.get(k) is not None)
        if len(annotations)>4096:
            raise ValueError("annotation budget")
    channels["pypdf_annotation_strings"] = text_hits(annotations)
    fields = reader.get_fields() or {}
    if len(fields)>1024:
        raise ValueError("form field budget")
    form = []
    for name, field in fields.items():
        form.append(str(name))
        form.extend(str(field.get(k)) for k in ("/T","/TU","/V","/DV")
                    if field.get(k) is not None)
    channels["pypdf_form_strings"] = text_hits(form)
    titles = []
    def visit(items, depth=0):
        if depth>32:
            raise ValueError("outline depth budget")
        for item in items:
            if isinstance(item,list):
                visit(item,depth+1)
            elif isinstance(item,dict) and item.get("/Title") is not None:
                titles.append(str(item["/Title"]))
                if len(titles)>4096:
                    raise ValueError("outline budget")
            else:
                raise ValueError("outline unavailable")
    visit(reader.outline)
    channels["pypdf_bookmark_titles"] = text_hits(titles)
    return {"status": "marker_detected" if any(channels.values()) else "no_marker_detected_in_named_channels",
            "marker_count": len(values), "channels": channels, "page_count": actual_pages,
            "artifact_sha256": hashlib.sha256(raw).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path); p.add_argument("markers", type=Path)
    a = p.parse_args()
    try:
        # Keep third-party diagnostic messages from exposing document contents.
        import pymupdf
        logging.disable(logging.CRITICAL)
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        result = probe(a.pdf, markers(a.markers))
    except Exception:
        # Third-party parse errors can include document material. No details here.
        print("PDF marker evidence unavailable", file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return int(result["status"] == "marker_detected")


if __name__ == "__main__":
    raise SystemExit(main())
