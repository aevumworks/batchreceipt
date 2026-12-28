"""Bind a pinned PPTX slide roster to exact PDF page anchors and an export policy."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from batchreceipt import unique_object
from examples.pptx_slide_sequence_receipt import parse, read
from examples.pdf_text_contract import bounded_bytes, MAX_PDF, MAX_TEXT


def plan_from_bytes(raw, pin):
    if not re.fullmatch("[0-9a-f]{64}", pin) or hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("plan pin mismatch")
    p = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if (type(p) is not dict or set(p) != {"source_sha256", "policy", "anchors"}
            or not isinstance(p["source_sha256"], str) or not re.fullmatch("[0-9a-f]{64}", p["source_sha256"])
            or p["policy"] not in ("all", "visible") or type(p["anchors"]) is not list
            or not 1 <= len(p["anchors"]) <= 128):
        raise ValueError("unsupported plan")
    out = {}
    for row in p["anchors"]:
        if type(row) is not dict or set(row) != {"slide_id", "anchor"}:
            raise ValueError("unsupported anchor")
        sid, anchor = row["slide_id"], row["anchor"]
        if (not isinstance(sid, str) or not re.fullmatch("[1-9][0-9]{0,9}", sid) or sid in out
                or not isinstance(anchor, str) or not 1 <= len(anchor) <= 256 or anchor.strip() != anchor
                or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in anchor)
                or anchor.splitlines() != [anchor] or anchor in out.values()):
            raise ValueError("ambiguous anchor")
        out[sid] = anchor
    return p["source_sha256"], p["policy"], out


def expected(source, plan):
    source_pin, policy, anchors = plan
    if hashlib.sha256(source).hexdigest() != source_pin:
        raise ValueError("source pin mismatch")
    roster = parse(source)
    if {r["id"] for r in roster} != set(anchors):
        raise ValueError("anchor roster differs from source")
    selected = [r["id"] for r in roster if r["visible"] or policy == "all"]
    if not selected:
        raise ValueError("empty selected slide roster")
    return selected, anchors


def match_pages(selected, anchors, pages):
    if len(pages) > 128:
        raise ValueError("page budget")
    reverse = {value: sid for sid, value in anchors.items()}
    observed = []
    used = 0
    for page in pages:
        used += len(page)
        if used > MAX_TEXT:
            raise ValueError("text budget")
        hits = [reverse[line] for line in page.splitlines() if line in reverse]
        observed.append(hits)
    wrong = [i + 1 for i, hits in enumerate(observed)
             if i >= len(selected) or hits != [selected[i]]]
    missing = list(range(len(observed) + 1, len(selected) + 1))
    return {"matched": not wrong and not missing, "expected_pages": len(selected),
            "delivered_pages": len(observed), "wrong_or_ambiguous_pages": wrong,
            "missing_page_ordinals": missing}


def review(source_path, pdf_path, plan_path, pin):
    import pymupdf
    plan = plan_from_bytes(bounded_bytes(plan_path, 65536), pin)
    selected, anchors = expected(read(source_path), plan)
    raw = bounded_bytes(pdf_path, MAX_PDF)
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        if not doc.is_pdf or doc.needs_pass or not 1 <= len(doc) <= 128:
            raise ValueError("unsupported PDF")
        pages = []
        used = 0
        for page in doc:
            text = page.get_text()
            used += len(text)
            if used > MAX_TEXT:
                raise ValueError("text budget")
            pages.append(text)
    return {**match_pages(selected, anchors, pages), "policy": plan[1],
            "reader_version": pymupdf.VersionBind, "plan_sha256": pin,
            "pdf_sha256": hashlib.sha256(raw).hexdigest()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "pdf", "plan"):
        p.add_argument(name, type=Path)
    p.add_argument("--require-plan-sha256", required=True)
    a = p.parse_args()
    try:
        result = review(a.source, a.pdf, a.plan, a.require_plan_sha256)
    except Exception:
        p.exit(2, "slide/PDF delivery evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["matched"])


if __name__ == "__main__":
    raise SystemExit(main())
