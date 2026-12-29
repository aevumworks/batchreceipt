"""Compare explicit workbook calculation policy declarations, not actual recalculation."""
from decimal import Decimal, InvalidOperation
from pathlib import Path
import re
from zipfile import ZipFile

from examples.xlsx_merge_receipt import S, MAX_FILE, MAX_EXPANDED, tag, xml

BOOLEAN = {"fullCalcOnLoad","forceFullCalc","calcOnSave","iterate","fullPrecision","concurrentCalc"}
INTEGER = {"iterateCount","concurrentManualCount"}
ENUM = {"calcMode":{"auto","autoNoTable","manual"},"refMode":{"A1","R1C1"}}
# Producer engine version and last-calculation state are not policy.
EXCLUDED = {"calcId","calcCompleted"}
KNOWN = BOOLEAN | INTEGER | ENUM.keys() | {"iterateDelta"} | EXCLUDED


def delta(value):
    if len(value)>64 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",value):
        raise ValueError("iteration delta budget or syntax")
    try:d=Decimal(value)
    except InvalidOperation as exc:raise ValueError("unsupported iteration delta") from exc
    if not d.is_finite() or d<0 or abs(d.as_tuple().exponent)>128:
        raise ValueError("unsupported iteration delta")
    if not d:return "0"
    _,digits,exponent=d.as_tuple()
    digits=list(digits)
    while digits[-1]==0:
        digits.pop();exponent+=1
    # No Decimal.normalize() context rounding.
    return "".join(map(str,digits))+"e"+str(exponent)


def read(path):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_FILE:
        raise ValueError("small local workbook required")
    with ZipFile(path) as archive:
        infos=archive.infolist()
        if len(infos)>1000 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("ambiguous or oversized workbook")
        book=xml(archive,"xl/workbook.xml")
    if book.tag!=tag(S,"workbook"):raise ValueError("unsupported workbook namespace")
    entries=book.findall(tag(S,"calcPr"))
    if not entries:return {}
    if len(entries)!=1 or len(entries[0]) or (entries[0].text or "").strip():
        raise ValueError("ambiguous calculation declaration")
    attrs=entries[0].attrib
    if set(attrs)-KNOWN:raise ValueError("unsupported calculation attribute")
    policy={}
    for key,value in attrs.items():
        if key in EXCLUDED:continue
        if key in BOOLEAN:
            if value not in {"true","false","0","1"}:raise ValueError("invalid calculation boolean")
            policy[key]=value in {"true","1"}
        elif key in INTEGER:
            if not re.fullmatch(r"0|[1-9][0-9]{0,9}",value) or int(value)>2**32-1:
                raise ValueError("unsupported calculation count")
            policy[key]=int(value)
        elif key in ENUM:
            if value not in ENUM[key]:raise ValueError("unsupported calculation mode")
            policy[key]=value
        else:
            policy[key]=delta(value)
    return policy


def compare(approved,delivered):
    before,after=read(approved),read(delivered)
    if not before:raise ValueError("approved workbook has no explicit selected calculation policy")
    return {"scope":"explicit_workbook_calculation_policy","matches":before==after,
            "reference":before,"delivery":after,
            "different":sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k)),
            "not_assessed":["calcId","calcCompleted","actual_recalculation","formula_result_correctness"]}


def main():
    # Use the fixed-snapshot combined entry point, not an unpinned approval path.
    import argparse,json
    from examples.xlsx_declaration_receipt import compare as combined, UNAVAILABLE
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r,code=combined(a.approved,a.delivered,None,["calculation-policy"],approved_sha256=a.require_approved_sha256)
    except UNAVAILABLE:p.exit(2,"calculation policy evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return code


if __name__=="__main__":raise SystemExit(main())
