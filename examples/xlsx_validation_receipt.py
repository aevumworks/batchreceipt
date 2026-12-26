"""Compare exact ordinary worksheet data-validation declarations, never evaluate them."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples.xlsx_merge_receipt import S, tag, selected_worksheet


def reference_bounds(ref):
    def cell(value):
        m=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6})",value)
        if not m: raise ValueError("invalid data-validation cell")
        x=0
        for c in m[1]: x=x*26+ord(c)-64
        y=int(m[2])
        if not 1<=x<=16384 or not 1<=y<=1048576:
            raise ValueError("cell outside worksheet grid")
        return x,y
    parts=ref.split(":")
    if len(parts) not in (1,2): raise ValueError("invalid range")
    a,b=cell(parts[0]),cell(parts[-1])
    if a[0]>b[0] or a[1]>b[1]: raise ValueError("reversed range")
    return a,b


def signature(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=True,sort_keys=True,
                                     separators=(",",":")).encode()).hexdigest()


def read(path,sheet):
    page=selected_worksheet(Path(path),sheet)
    if any(el.tag.rsplit("}",1)[-1] in ("dataValidations","dataValidation")
           and el.tag not in (tag(S,"dataValidations"),tag(S,"dataValidation"))
           for el in page.iter()):
        raise ValueError("extended validation declarations unsupported")
    containers=page.findall(tag(S,"dataValidations"))
    if len(containers)>1: raise ValueError("ambiguous validation container")
    if not containers: return None,{}
    container=containers[0]
    rules=list(container)
    if (len(rules)>512 or any(el.tag!=tag(S,"dataValidation") for el in rules)
            or ("count" in container.attrib and container.get("count")!=str(len(rules)))):
        raise ValueError("invalid validation declaration count")
    metadata=signature({k:v for k,v in container.attrib.items() if k!="count"})
    result={}
    for el in rules:
        ranges=el.get("sqref","").split()
        if not ranges or len(ranges)>512 or len(set(ranges))!=len(ranges):
            raise ValueError("invalid validation range roster")
        for ref in ranges: reference_bounds(ref)
        children=list(el)
        if (len(children)>2 or len(set(c.tag for c in children))!=len(children)
                or any(c.tag not in (tag(S,"formula1"),tag(S,"formula2"))
                       or c.attrib or len(c) for c in children)):
            raise ValueError("unsupported validation formula declarations")
        fields={k:v for k,v in el.attrib.items() if k!="sqref"}
        formulas={c.tag.rsplit("}",1)[-1]:c.text for c in children}
        # Retain every explicitly stored attribute and formula, but report
        # only rule digests and ranges (not formula or prompt contents).
        key=signature([ranges,fields,formulas])
        if key in result: raise ValueError("duplicate validation declaration")
        result[key]=ranges
    return metadata,result


def compare(approved,delivered,sheet):
    ma,a=read(approved,sheet);mb,b=read(delivered,sheet)
    if not a: raise ValueError("reference has no ordinary validation declarations")
    def entries(keys,source):
        return [{"rule_sha256":key,"ranges":source[key]} for key in sorted(keys)]
    return {"scope":"selected_sheet_exact_explicit_validation_declarations",
            "matches":ma==mb and list(a)==list(b),"reference_count":len(a),"delivery_count":len(b),
            "container_matches":ma==mb,"rule_order_matches":list(a)==list(b),"missing_rules":entries(a.keys()-b.keys(),a),
            "added_rules":entries(b.keys()-a.keys(),b)}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True)
    args=p.parse_args(argv)
    try: result=compare(args.approved,args.delivered,args.sheet)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"validation declaration review unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":raise SystemExit(main())
