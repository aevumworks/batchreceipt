"""Read-only comparison of simple independent decimal ODT list starts."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile, BadZipFile

T = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
O = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
S = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
LIMIT = 4 * 1024 * 1024


def positive(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9]{1,7}", value) is None:
        raise ValueError("bounded positive integer required")
    result = int(value)
    if not 1 <= result <= 1000000:
        raise ValueError("start or count out of range")
    return result


def read_xml(zipfile, name):
    infos = [i for i in zipfile.infolist() if i.filename == name]
    if len(infos) != 1 or infos[0].file_size > LIMIT:
        raise ValueError("unique bounded XML member required")
    with zipfile.open(infos[0]) as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("XML budget")
    text = raw.decode("utf-8-sig")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)", text, re.I):
        raise ValueError("DTD unsupported")
    return ET.fromstring(text)


def project(path):
    with ZipFile(path) as z:
        content, styles = (read_xml(z, n) for n in ("content.xml", "styles.xml"))
    if (content.get(O+"version") != "1.3" or styles.get(O+"version") != "1.3"):
        raise ValueError("ODF 1.3 profile required")
    body = content.find(O+"body/"+O+"text")
    if body is None:
        raise ValueError("ODF text body required")
    lists = body.findall(T+"list")
    if len(lists) != len(list(body.iter(T+"list"))) or len(lists) > 1000:
        raise ValueError("only direct, independent top-level lists supported")
    roster = []
    for node in lists:
        if (node.get(T+"continue-list") is not None or
                node.get(T+"continue-numbering") not in (None,"false","0")):
            raise ValueError("continuation unsupported")
        name = node.get(T+"style-name")
        if not name:
            raise ValueError("explicit list style required")
        definitions = [x for root in (content, styles) for x in root.iter(T+"list-style")
                       if x.get(S+"name")==name]
        if len(definitions) != 1:
            raise ValueError("unique list style required")
        levels = [x for x in definitions[0] if x.get(T+"level") == "1"]
        if (len(levels) != 1 or levels[0].tag != T+"list-level-style-number"
                or levels[0].get(S+"num-format") != "1"):
            raise ValueError("decimal level-one style required")
        items = list(node)
        if not items or any(x.tag != T+"list-item" for x in items) or len(items)>1000000:
            raise ValueError("nonempty list of ordinary items required")
        if any(x.get(T+"style-override") is not None or x.find(T+"number") is not None
               for x in items):
            raise ValueError("item override or explicit label unsupported")
        if any(x.get(T+"start-value") is not None for x in items[1:]):
            raise ValueError("mid-list restart unsupported")
        start = positive(items[0].get(T+"start-value", levels[0].get(T+"start-value","1")))
        misplaced = node.get(T+"start-value") is not None
        roster.append({"start":start, "items":len(items), "misplaced_start":misplaced})
    return roster


def validate_plan(plan):
    if type(plan) is not list or len(plan)>1000:
        raise ValueError("bounded list plan")
    for row in plan:
        if type(row) is not dict or set(row)!={"start","items"} or any(
                type(row[k]) is not int or not 1<=row[k]<=1000000 for k in row):
            raise ValueError("explicit positive start and item count required")
    return plan


def review(plan, path):
    expected = validate_plan(plan)
    actual = project(path)
    return {"match": len(expected)==len(actual) and all(
            not a["misplaced_start"] and e=={k:a[k] for k in ("start","items")}
            for e,a in zip(expected,actual)), "expected":expected, "observed":actual}


def unique(pairs):
    result = {}
    for k,v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k]=v
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved", type=Path)
    p.add_argument("odt", type=Path)
    p.add_argument("--approved-sha256", required=True)
    args=p.parse_args()
    try:
        with args.approved.open("rb") as f:
            source=f.read(LIMIT+1)
        if len(source)>LIMIT or hashlib.sha256(source).hexdigest()!=args.approved_sha256:
            raise ValueError("approved plan pin or byte budget")
        result=review(json.loads(source, object_pairs_hook=unique), args.odt)
    except (ValueError, OSError, RuntimeError, BadZipFile, ET.ParseError, RecursionError):
        p.exit(2,"ODT list evidence unavailable\n")
    print(json.dumps(result, sort_keys=True))
    return int(not result["match"])


if __name__=="__main__":
    raise SystemExit(main())
