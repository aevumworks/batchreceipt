"""Check selected stored chart caches against the same XLSX's literal source cells."""
import argparse
from decimal import InvalidOperation
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile,BadZipFile

from examples.xlsx_chart_binding_receipt import read
from examples.xlsx_chart_cache_receipt import numeric,snapshot,count_cells
from examples.xlsx_merge_receipt import S,R,P,tag,xml,selected_worksheet


def coordinate(text):
    match=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]*)",text)
    if not match:raise ValueError("unsupported coordinate")
    col=0
    for c in match[1]:col=col*26+ord(c)-64
    return col,int(match[2])


def letters(col):
    name=""
    while col:
        col,n=divmod(col-1,26);name=chr(n+65)+name
    return name


def coordinates(reference):
    count_cells(reference);a,b=map(coordinate,reference["cells"])
    return [letters(c)+str(r) for r in range(a[1],b[1]+1) for c in range(a[0],b[0]+1)]


def simple_text(element):
    if element is None or len(element)!=1 or element[0].tag!=tag(S,"t") or len(element[0]):
        raise ValueError("unsupported rich or absent text")
    return element[0].text or ""


def shared_strings(path):
    with ZipFile(path) as z:
        rels=xml(z,"xl/_rels/workbook.xml.rels")
        if rels.tag!=tag(P,"Relationships"):raise ValueError("unsupported shared string relationships")
        rows=[r for r in rels.findall(tag(P,"Relationship")) if r.get("Type")==R+"/sharedStrings"]
        if len(rows)!=1 or rows[0].get("TargetMode","Internal")!="Internal" or rows[0].get("Target") not in {"sharedStrings.xml","/xl/sharedStrings.xml"}:
            raise ValueError("unsupported shared string binding")
        root=xml(z,"xl/sharedStrings.xml")
        if root.tag!=tag(S,"sst"):raise ValueError("unsupported shared string store")
        return root.findall(tag(S,"si"))


def cell_value(c,path,strings):
    if c.findall(tag(S,"f")):raise ValueError("formula source outside literal scope")
    typ=c.get("t","n");values=c.findall(tag(S,"v"))
    if typ=="inlineStr":
        inline=c.findall(tag(S,"is"))
        if len(inline)!=1 or values:raise ValueError("ambiguous inline string")
        return "text",simple_text(inline[0])
    if len(values)!=1 or len(values[0]):raise ValueError("missing literal value")
    v=values[0].text or ""
    if typ=="n":return "numeric",numeric(v)
    if typ=="str":return "text",v
    if typ=="s":
        if not re.fullmatch(r"0|[1-9][0-9]{0,8}",v):raise ValueError("invalid shared string index")
        if not strings:strings.append(shared_strings(path))
        i=int(v)
        if i>=len(strings[0]):raise ValueError("missing shared string")
        return "text",simple_text(strings[0][i])
    raise ValueError("unsupported literal cell type")


def review(workbook,sheet,pin):
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/"workbook.xlsx"
        if snapshot(workbook,path)!=pin:raise ValueError("snapshot digest mismatch")
        chart=read(path,sheet,include_cache=True)
        if chart is None:raise ValueError("chart unavailable")
        groups=[];total=0;wanted={}
        for i,series in enumerate(chart["series"]):
            for kind in ("category","value"):
                group=series[kind];ref=group["reference"];cells=coordinates(ref);total+=len(cells)
                if total>16384:raise ValueError("aggregate chart point budget")
                groups.append((i,kind,ref,group["cache"],cells));wanted.setdefault(ref["sheet"],set()).update(cells)
        indexed={};strings=[]
        for source,selected in wanted.items():
            page=selected_worksheet(path,source);data=page.findall(tag(S,"sheetData"))
            if len(data)!=1:raise ValueError("unsupported sheet data")
            values={}
            for cell in data[0].findall(tag(S,"row")+"/"+tag(S,"c")):
                key=cell.get("r")
                if key not in selected:continue
                if key in values:raise ValueError("duplicate selected cell")
                values[key]=cell_value(cell,path,strings)
            if set(values)!=selected:raise ValueError("missing source literal cell")
            indexed[source]=values
        rows=[]
        for i,kind,ref,cache,cells in groups:
            points=dict(cache.get("points",[]));bad=[]
            for idx,cell in enumerate(cells):
                typ,value=indexed[ref["sheet"]][cell]
                if typ!=cache.get("kind") or points.get(idx)!=value:bad.append(cell)
            rows.append({"series":i,"role":kind,"source_sheet":ref["sheet"],"mismatched_cells":bad,
                         "matched":not bad and cache["status"]=="complete"})
        return {"scope":"same_snapshot_literal_chart_source_consistency","matches":all(r["matched"] for r in rows),
                "workbook_sha256":pin,"rows":rows,"rendered":False,"formulas_evaluated":False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("workbook",type=Path);p.add_argument("--sheet",required=True);p.add_argument("--require-workbook-sha256",required=True);a=p.parse_args()
    try:r=review(a.workbook,a.sheet,a.require_workbook_sha256)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError,InvalidOperation):
        p.exit(2,"chart literal-source review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
