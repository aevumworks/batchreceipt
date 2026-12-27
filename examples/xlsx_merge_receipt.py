"""Compare explicitly selected XLSX worksheet merged range declarations."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

S="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P="http://schemas.openxmlformats.org/package/2006/relationships"
MAX_FILE=8*1024*1024
MAX_EXPANDED=64*1024*1024


def tag(ns,name):
    return "{"+ns+"}"+name


def xml(archive,name):
    info=archive.getinfo(name)
    if info.file_size>MAX_FILE:
        raise ValueError("selected XML exceeds budget")
    text=archive.read(info).decode("utf-8-sig")
    if "<!DOCTYPE" in text.upper() or "<!ENTITY" in text.upper():
        raise ValueError("unsupported XML declarations")
    return ET.fromstring(text)


def rectangle(ref):
    match=re.fullmatch(r"([A-Z]{1,3})([1-9][0-9]{0,6}):([A-Z]{1,3})([1-9][0-9]{0,6})",ref)
    if not match:
        raise ValueError("expected canonical rectangular cell range")
    def col(chars):
        result=0
        for c in chars:result=result*26+ord(c)-64
        return result
    c1,r1,c2,r2=match.groups()
    x1,y1,x2,y2=col(c1),int(r1),col(c2),int(r2)
    if not (1<=x1<=x2<=16384 and 1<=y1<=y2<=1048576 and (x1,y1)!=(x2,y2)):
        raise ValueError("merge range outside scope")
    return x1,y1,x2,y2


def selected_worksheet(path,sheet_name, *, with_part=False):
    if not path.is_file() or path.stat().st_size>MAX_FILE or not sheet_name:
        raise ValueError("expected small trusted XLSX and explicit sheet")
    with ZipFile(path) as archive:
        infos=archive.infolist()
        names=[i.filename for i in infos]
        if len(infos)>1000 or len(set(names))!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("ambiguous or oversized workbook")
        book=xml(archive,"xl/workbook.xml")
        if book.tag!=tag(S,"workbook"):
            raise ValueError("unsupported workbook namespace")
        sheets=[el for el in book.findall(f"{tag(S,'sheets')}/{tag(S,'sheet')}")
                if el.get("name")==sheet_name]
        if len(sheets)!=1:
            raise ValueError("selected worksheet unavailable")
        rid=sheets[0].get(tag(R,"id"))
        rels=xml(archive,"xl/_rels/workbook.xml.rels")
        if rels.tag!=tag(P,"Relationships") or not rid:
            raise ValueError("worksheet relationships unavailable")
        matches=[el for el in rels.findall(tag(P,"Relationship")) if el.get("Id")==rid]
        if len(matches)!=1 or matches[0].get("Type")!=R+"/worksheet" or matches[0].get("TargetMode","Internal")!="Internal":
            raise ValueError("unsupported worksheet relationship")
        target=matches[0].get("Target","")
        if target.startswith("/xl/"):
            name=target[1:]
        elif target.startswith("worksheets/"):
            name="xl/"+target
        else:
            raise ValueError("unsupported worksheet target")
        if not re.fullmatch(r"xl/worksheets/[A-Za-z0-9_-]+\.xml",name):
            raise ValueError("unsupported worksheet path")
        page=xml(archive,name)
        if page.tag!=tag(S,"worksheet"):
            raise ValueError("unsupported worksheet namespace")
        return (page,name) if with_part else page


def read(path,sheet_name):
    page=selected_worksheet(path,sheet_name)
    lists=page.findall(tag(S,"mergeCells"))
    if len(lists)>1:
        raise ValueError("ambiguous merge declarations")
    if not lists:
        return set()
    children=list(lists[0])
    if (len(children)>512 or any(el.tag!=tag(S,"mergeCell") for el in children)
            or ("count" in lists[0].attrib and lists[0].get("count")!=str(len(children)))):
        raise ValueError("unsupported merge declaration count")
    ranges={}
    for el in children:
        ref=el.get("ref","")
        box=rectangle(ref)
        if ref in ranges:
            raise ValueError("duplicate merged range")
        if any(max(box[0],a[0])<=min(box[2],a[2]) and max(box[1],a[1])<=min(box[3],a[3])
               for a in ranges.values()):
            raise ValueError("overlapping merged ranges")
        ranges[ref]=box
    return set(ranges)

def compare(approved,delivered,sheet):
    a,b=read(approved,sheet),read(delivered,sheet)
    return {"scope":"selected_worksheet_explicit_merged_ranges","matches":a==b,
            "reference_count":len(a),"delivery_count":len(b),
            "missing_ranges":sorted(a-b),"added_ranges":sorted(b-a)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True)
    a=p.parse_args()
    try:r=compare(a.approved,a.delivered,a.sheet)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"merged-range review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
