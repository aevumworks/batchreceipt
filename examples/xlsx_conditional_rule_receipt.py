"""Compare ordinary literal numeric conditional rules on an explicitly selected sheet."""
import argparse
from decimal import Decimal,InvalidOperation
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from examples.xlsx_merge_receipt import S,tag,xml,selected_worksheet
from examples.xlsx_number_format_receipt import coords,integer

def color(el):
    if el is None or set(el.attrib)!={"rgb"} or list(el) or (el.text or "").strip() or not re.fullmatch("[0-9A-Fa-f]{8}",el.attrib["rgb"]):
        raise ValueError("unsupported differential color")
    return el.attrib["rgb"].upper()

def style(el):
    if el.tag!=tag(S,"dxf") or el.attrib or not len(el) or (el.text or "").strip():
        raise ValueError("unsupported differential style")
    out={}
    for sub in el:
        if sub.attrib or (sub.text or "").strip() or len(sub)!=1:
            raise ValueError("unsupported differential style")
        if sub.tag==tag(S,"font") and sub[0].tag==tag(S,"color") and "font_rgb" not in out:
            out["font_rgb"]=color(sub[0])
        elif sub.tag==tag(S,"fill") and sub[0].tag==tag(S,"patternFill") and "fill_rgb" not in out:
            pattern=sub[0]
            # Only the XlsxWriter differential solid-background representation.
            if pattern.attrib or len(pattern)!=1 or pattern[0].tag!=tag(S,"bgColor") or (pattern.text or "").strip():
                raise ValueError("unsupported differential pattern")
            out["fill_rgb"]=color(pattern[0])
        else:raise ValueError("unsupported differential style component")
    return out

def ranges(value):
    if not isinstance(value,str) or not value or len(value)>4096:raise ValueError("unsupported rule range")
    result=[]
    for item in value.split():
        ends=item.split(":")
        if not 1<=len(ends)<=2:raise ValueError("unsupported rule range")
        coords(list(dict.fromkeys(ends)))
        def axis(cell):
            m=re.fullmatch(r"([A-Z]+)([0-9]+)",cell);col=0
            for ch in m[1]:col=col*26+ord(ch)-64
            return int(m[2]),col
        if len(ends)==2 and any(x>y for x,y in zip(axis(ends[0]),axis(ends[1]))):
            raise ValueError("reversed range")
        result.append(item)
    if len(result)>256 or len(result)!=len(set(result)):raise ValueError("range budget or duplicate")
    return sorted(result)

def observe(path,sheet):
    page=selected_worksheet(path,sheet)
    # Extension rule sets may alter the approved visual logic; fail closed.
    direct=set(page.findall(tag(S,"conditionalFormatting")))
    for node in page.iter():
        local=node.tag.rsplit("}",1)[-1]
        if local in ("extLst","AlternateContent","conditionalFormattings") or (local=="conditionalFormatting" and node not in direct):
            raise ValueError("extended conditional rules not covered")
    with ZipFile(path) as archive:
        styles=xml(archive,"xl/styles.xml")
    if styles.tag!=tag(S,"styleSheet"):raise ValueError("unsupported styles namespace")
    groups=styles.findall(tag(S,"dxfs"))
    if len(groups)>1:raise ValueError("ambiguous differential styles")
    dxfs=list(groups[0]) if groups else []
    if len(dxfs)>65536 or (groups and "count" in groups[0].attrib and integer(groups[0].get("count"))!=len(dxfs)):
        raise ValueError("invalid differential style table")
    out={}
    for block in page.findall(tag(S,"conditionalFormatting")):
        if set(block.attrib)!={"sqref"} or not len(block):raise ValueError("unsupported conditional group")
        covered=ranges(block.get("sqref"))
        for rule in block:
            if rule.tag!=tag(S,"cfRule") or not {"type","dxfId","priority","operator"}<=rule.attrib.keys() or set(rule.attrib)-{"type","dxfId","priority","operator","stopIfTrue"}:
                raise ValueError("unsupported conditional rule attributes")
            if rule.get("type")!="cellIs" or rule.get("operator") not in ("greaterThan","lessThan","greaterThanOrEqual","lessThanOrEqual","equal","notEqual","between","notBetween"):
                raise ValueError("only ordinary numeric comparisons supported")
            stop=rule.get("stopIfTrue","0")
            if stop not in ("0","1","true","false"):raise ValueError("invalid stop flag")
            arity=2 if rule.get("operator") in ("between","notBetween") else 1
            if len(rule)!=arity:raise ValueError("unsupported threshold count")
            nums=[]
            for formula in rule:
                if formula.tag!=tag(S,"formula") or formula.attrib or list(formula):
                    raise ValueError("unsupported threshold")
                num=formula.text or ""
                if len(num)>64 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?",num):
                    raise ValueError("literal numeric threshold required")
                try:d=Decimal(num)
                except InvalidOperation:raise ValueError("invalid threshold") from None
                if not d.is_finite() or abs(d.adjusted())>308:raise ValueError("threshold out of supported bounds")
                nums.append(num)
            priority=integer(rule.get("priority"));idx=integer(rule.get("dxfId"))
            if priority==0 or priority in out or len(out)>=4096 or idx>=len(dxfs):raise ValueError("invalid rule priority/style")
            out[priority]={"priority":priority,"ranges":covered,"operator":rule.get("operator"),**({"literal_threshold":nums[0]} if arity==1 else {"literal_thresholds":nums}),"stop_if_true":stop in ("1","true"),"style":style(dxfs[idx])}
    return [out[p] for p in sorted(out)]

def compare(approved,delivered,sheet):
    a,b=observe(approved,sheet),observe(delivered,sheet)
    return {"scope":"selected_sheet_literal_numeric_rgb_conditional_rule_declarations","matches":a==b,
            "approved_rules":len(a),"delivered_rules":len(b),
            "approved":a,"delivered":b}

def main():
    from examples.xlsx_declaration_receipt import compare as combined
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--sheet",required=True);p.add_argument("--require-approved-sha256",required=True)
    a=p.parse_args()
    try:r,code=combined(a.approved,a.delivered,a.sheet,["conditional-rule"],approved_sha256=a.require_approved_sha256)
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,BadZipFile,ET.ParseError):p.exit(2,"conditional rule review unavailable\n")
    print(json.dumps(r,sort_keys=True));return code
if __name__=="__main__":raise SystemExit(main())
