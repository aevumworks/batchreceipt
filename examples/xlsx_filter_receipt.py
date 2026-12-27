"""Compare explicit worksheet AutoFilter ranges and ordinary stored value lists."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples.xlsx_merge_receipt import S, tag, rectangle, selected_worksheet


def read(path,sheet):
    page=selected_worksheet(Path(path),sheet)
    elements=page.findall(tag(S,"autoFilter"))
    if len(elements)>1:raise ValueError("ambiguous AutoFilter")
    if not elements:return None
    root=elements[0]
    if set(root.attrib)!={"ref"} or any((el.text or "").strip() or (el.tail or "").strip() for el in root.iter()):raise ValueError("unsupported AutoFilter attributes")
    bounds=rectangle(root.get("ref",""))
    columns={}
    for col in root:
        if col.tag!=tag(S,"filterColumn") or set(col.attrib)-{"colId","hiddenButton","showButton"}:
            raise ValueError("unsupported filter declaration")
        index=col.get("colId","")
        if not re.fullmatch(r"0|[1-9][0-9]{0,4}",index):raise ValueError("invalid column ID")
        idx=int(index)
        if idx>=bounds[2]-bounds[0]+1 or idx in columns:
            raise ValueError("ambiguous or unavailable filter column")
        flags={k:v for k,v in col.attrib.items() if k!="colId"}
        if any(v not in ("0","1","true","false") for v in flags.values()):
            raise ValueError("invalid filter button declaration")
        if len(col)!=1 or col[0].tag!=tag(S,"filters") or set(col[0].attrib)-{"blank"}:
            raise ValueError("only ordinary value-list filters supported")
        f=col[0]
        if f.get("blank","0") not in ("0","1","true","false") or len(f)>512:
            raise ValueError("invalid or oversized filter list")
        values=[]
        for item in f:
            if item.tag!=tag(S,"filter") or set(item.attrib)!={"val"} or len(item):
                raise ValueError("unsupported filter list member")
            value=item.get("val")
            if len(value)>32767:raise ValueError("filter value exceeds limit")
            values.append(value)
        if len(values)!=len(set(values)) or (not values and f.get("blank","0") not in ("1","true")):
            raise ValueError("duplicate or empty filter list")
        columns[idx]=(flags,dict(f.attrib),tuple(sorted(values)))
    return root.get("ref"),columns


def normalized(data):
    # ECMA-376 Part 4, 5th ed. Dec 2016 Transitional sml.xsd:
    # CT_FilterColumn hiddenButton=false/showButton=true; CT_Filters blank=false.
    # Calendar/date group types are explicitly outside the supported scope.
    if data is None:return None
    ref,columns=data
    def boolean(value):return value in ("1","true")
    return ref,{i:(boolean(flags.get("hiddenButton","false")),
                   boolean(flags.get("showButton","true")),
                   boolean(filters.get("blank","false")),values)
                for i,(flags,filters,values) in columns.items()}


def compare(approved,delivered,sheet,*,normalize_defaults=False):
    a,b=read(approved,sheet),read(delivered,sheet)
    if a is None:raise ValueError("reference has no worksheet AutoFilter")
    literal=a==b
    if normalize_defaults:a,b=normalized(a),normalized(b)
    result={"scope":"selected_worksheet_autofilter_schema_defaults" if normalize_defaults else "selected_worksheet_stored_autofilter_value_lists",
            "matches":a==b,
            "delivered_filter_present":b is not None,
            "range_status":"missing" if b is None else "same" if a[0]==b[0] else "changed",
            "criteria_status":"missing" if b is None else "same" if a[1]==b[1] else "changed",
            "reference_column_count":len(a[1]),"delivery_column_count":0 if b is None else len(b[1])}
    if normalize_defaults:result["literal_declarations_match"]=literal
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path);p.add_argument("--sheet",required=True)
    p.add_argument("--normalize-defaults",action="store_true",help="apply three scoped Transitional schema boolean defaults; retain literal comparison")
    a=p.parse_args(argv)
    try:r=compare(a.approved,a.delivered,a.sheet,normalize_defaults=a.normalize_defaults)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"worksheet AutoFilter review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
