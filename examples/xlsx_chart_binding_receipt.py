"""Compare one attached ordinary bar/line chart's explicit category/value references."""
import argparse
import json
from pathlib import Path,PurePosixPath
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile,ZipFile
from examples.xlsx_merge_receipt import S,R,P,tag,xml,selected_worksheet
from examples.xlsx_named_reference_receipt import target

C="http://schemas.openxmlformats.org/drawingml/2006/chart"
X="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing"

def relationship(z,part,rid,kind,folder):
    p=PurePosixPath(part)
    root=xml(z,str(p.parent/"_rels"/(p.name+".rels")))
    if root.tag!=tag(P,"Relationships") or not rid:raise ValueError("missing relationship")
    matches=[el for el in root.findall(tag(P,"Relationship")) if el.get("Id")==rid]
    if len(matches)!=1 or matches[0].get("Type")!=R+"/"+kind or matches[0].get("TargetMode","Internal")!="Internal":
        raise ValueError("unsupported chart relationship")
    t=matches[0].get("Target","")
    if t.startswith("/xl/"+folder+"/"):t=t[1:]
    elif t.startswith("../"+folder+"/"):t="xl/"+t[3:]
    if not re.fullmatch(r"xl/"+folder+r"/[A-Za-z0-9_-]+\.xml",t):raise ValueError("unsupported chart path")
    return t

def read(path,sheet,*,include_cache=False):
    path=Path(path)
    page,part=selected_worksheet(path,sheet,with_part=True)
    drawings=page.findall(tag(S,"drawing"))
    if not drawings:return None
    if len(drawings)!=1:raise ValueError("ambiguous sheet drawing")
    with ZipFile(path) as z:
        drawing=relationship(z,part,drawings[0].get(tag(R,"id")),"drawing","drawings")
        root=xml(z,drawing)
        if root.tag!=tag(X,"wsDr"):raise ValueError("unsupported drawing")
        charts=root.findall(".//"+tag(C,"chart"))
        if not charts:return None
        if len(charts)!=1:raise ValueError("select a sheet with exactly one chart")
        chart=xml(z,relationship(z,drawing,charts[0].get(tag(R,"id")),"chart","charts"))
        if chart.tag!=tag(C,"chartSpace"):raise ValueError("unsupported chart")
        plots=chart.findall(tag(C,"chart")+"/"+tag(C,"plotArea"))
        if len(plots)!=1:raise ValueError("ambiguous plot")
        kinds=[child for child in plots[0] if child.tag.startswith("{"+C+"}") and child.tag.endswith("Chart")]
        if len(kinds)!=1 or kinds[0].tag not in {tag(C,"barChart"),tag(C,"lineChart")}:
            raise ValueError("unsupported combined or non-bar/line chart")
        book=xml(z,"xl/workbook.xml")
        names=[e.get("name") for e in book.findall(tag(S,"sheets")+"/"+tag(S,"sheet"))]
        if any(not n for n in names) or len({n.casefold() for n in names})!=len(names):raise ValueError("ambiguous sheets")
        series=kinds[0].findall(tag(C,"ser"))
        if not 1<=len(series)<=128:raise ValueError("unsupported series count")
        def ref(ser,key,allowed):
            groups=ser.findall(tag(C,key))
            if len(groups)!=1 or len(groups[0])!=1 or groups[0][0].tag not in {tag(C,n) for n in allowed}:
                raise ValueError("unsupported range source")
            formulas=groups[0][0].findall(tag(C,"f"))
            if len(formulas)!=1:raise ValueError("missing range formula")
            reference=target(formulas[0].text,names)
            if not include_cache:return reference
            from examples.xlsx_chart_cache_receipt import cache_values
            return {"reference":reference,"cache":cache_values(groups[0][0],reference)}
        records=[]
        for ser in series:
            order=ser.findall(tag(C,"order"))
            if len(order)!=1 or not re.fullmatch(r"0|[1-9][0-9]{0,2}",order[0].get("val","")):raise ValueError("invalid order")
            records.append((int(order[0].get("val")),ref(ser,"cat",("numRef","strRef")),ref(ser,"val",("numRef",))))
        if sorted(r[0] for r in records)!=list(range(len(records))):raise ValueError("ambiguous order")
        return {"chart_kind":kinds[0].tag.split("}")[-1],"series":[{"category":a,"value":b} for _,a,b in sorted(records)]}

def compare(approved,received,sheet):
    a,b=read(approved,sheet),read(received,sheet)
    if a is None:raise ValueError("approved chart unavailable")
    return {"scope":"selected_sheet_single_chart_reference_declarations","matches":a==b,"reference":a,"delivery":b}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path);p.add_argument("--sheet",required=True)
    args=p.parse_args(argv)
    try:r=compare(args.approved,args.received,args.sheet)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"chart binding review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
