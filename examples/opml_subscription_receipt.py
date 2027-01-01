"""Read-only receipt for a bounded, trusted, ordinary local OPML export."""
import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = "{https://freshrss.org/opml}"
LIMIT = 16 * 1024 * 1024
PRIORITIES = {"important", "main", "category", "feed", "hidden"}


def roster(raw):
    if len(raw) > LIMIT:
        raise ValueError("bounded input required")
    text = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I):
        raise ValueError("ordinary document required")
    root = ET.fromstring(text)
    if root.tag != "opml" or len(root.findall("body")) != 1:
        raise ValueError("ordinary OPML required")
    rows = {}
    categories = set()
    stack = [(node, ()) for node in reversed(list(root.find("body")))]
    count = 0
    while stack:
        node, parent = stack.pop()
        count += 1
        if count > 100000 or len(parent) > 64 or node.tag != "outline":
            raise ValueError("unsupported outline structure")
        label = node.get("text", node.get("title"))
        if not label:
            raise ValueError("outline label required")
        url = node.get("xmlUrl")
        if url is None:
            if not len(node) or node.get("type") or node.get("url") or node.get(NS + "opmlUrl") is not None:
                raise ValueError("only ordinary folder and RSS outlines supported")
            path = parent + (label,)
            if path in categories:
                raise ValueError("ambiguous folder identity")
            categories.add(path)
            stack.extend((child, path) for child in reversed(list(node)))
            continue
        if not url or len(node) or node.get("type", "rss").lower() != "rss":
            raise ValueError("only ordinary RSS outlines supported")
        if node.get("category") is not None:
            raise ValueError("alternate category declaration unsupported")
        key = (parent, url)
        if key in rows:
            raise ValueError("ambiguous subscription identity")
        ttl = node.get(NS + "ttl")
        if ttl is not None and (not re.fullmatch(r"-?[1-9][0-9]{0,9}", ttl)):
            raise ValueError("unsupported TTL declaration")
        priority = node.get(NS + "priority")
        if priority is not None and priority not in PRIORITIES:
            raise ValueError("unsupported priority declaration")
        rows[key] = (label, ttl, priority)
    return rows


def review(reference, candidate, expected_sha256):
    if hashlib.sha256(reference).hexdigest() != expected_sha256:
        raise ValueError("reference digest mismatch")
    source, target = roster(reference), roster(candidate)
    common = source.keys() & target.keys()
    diff = {
        "missing_memberships": len(source.keys() - target.keys()),
        "extra_memberships": len(target.keys() - source.keys()),
        "label_changes": sum(source[k][0] != target[k][0] for k in common),
        "ttl_declaration_changes": sum(source[k][1] != target[k][1] for k in common),
        "priority_declaration_changes": sum(source[k][2] != target[k][2] for k in common),
    }
    return {"status": "match" if not any(diff.values()) else "mismatch",
            "source_subscriptions": len(source), "candidate_subscriptions": len(target), **diff}


def read_bounded(path):
    with Path(path).open("rb") as f:
        return f.read(LIMIT + 1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference")
    p.add_argument("candidate")
    p.add_argument("--expected-sha256", required=True)
    args = p.parse_args()
    try:
        result = review(read_bounded(args.reference), read_bounded(args.candidate), args.expected_sha256)
    except (OSError, ValueError, ET.ParseError, UnicodeError):
        print(json.dumps({"status": "unavailable"}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "match" else 1


if __name__ == "__main__":
    sys.exit(main())
