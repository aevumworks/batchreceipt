"""Compare an explicitly selected ordinary XLSX table's declared data binding."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile,ZipFile

from examples.xlsx_merge_receipt import MAX_EXPANDED,S,R,P,tag,xml,selected_worksheet,rectangle
from examples.xlsx_named_reference_receipt import NAME


def bounded_int(value,minimum,maximum):
    if not isinstance(value,str) or not re.fullmatch(r"0|[1-9][0-9]{0,7}",value) or not minimum<=int(value)<=maximum:
        raise ValueError("invalid table metadata integer")
    return int(value)


def read(path,sheet,name):
    path=Path(path)
    if not NAME.fullmatch(name):raise ValueError("expected explicit ASCII table name")
    page,part=selected_worksheet(path,sheet,with_part=True)
    lists=page.findall(tag(S,"tableParts"))
    if len(lists)>1:raise ValueError("ambiguous table parts")
    if not lists:return None
    parts=list(lists[0])
    if len(parts)>128 or any(el.tag!=tag(S,"tablePart") or set(el.attrib)!={tag(R,"id")} for el in parts):
        raise ValueError("unsupported table parts")
    if "count" in lists[0].attrib and bounded_int(lists[0].get("count"),0,128)!=len(parts):
        raise ValueError("table count mismatch")
    rids=[el.get(tag(R,"id")) for el in parts]
    if any(not rid for rid in rids) or len(set(rids))!=len(rids):raise ValueError("duplicate table relationship")
    relpart=str(PurePosixPath(part).parent/"_rels"/(PurePosixPath(part).name+".rels"))
    with ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>1000 or len({i.filename for i in infos})!=len(infos) or sum(i.file_size for i in infos)>MAX_EXPANDED:
            raise ValueError("unsupported workbook inventory")
        if not parts:return None
        rels=xml(z,relpart)
        if rels.tag!=tag(P,"Relationships"):raise ValueError("invalid table relationships")
        bindings=[]
        paths=set()
        for rid in rids:
            m=[el for el in rels.findall(tag(P,"Relationship")) if el.get("Id")==rid]
            if len(m)!=1 or m[0].get("Type")!=R+"/table" or m[0].get("TargetMode","Internal")!="Internal":
                raise ValueError("unresolved table relationship")
            target=m[0].get("Target","")
            if target.startswith("/xl/tables/"):target=target[1:]
            elif target.startswith("../tables/"):target="xl/"+target[3:]
            if not re.fullmatch(r"xl/tables/[A-Za-z0-9_-]+\.xml",target) or target in paths:
                raise ValueError("unsupported or duplicate table part")
            paths.add(target)
            table=xml(z,target)
            if table.tag!=tag(S,"table"):raise ValueError("invalid table root")
            stored=table.get("name",table.get("displayName",""));display=table.get("displayName","")
            if not NAME.fullmatch(stored) or not NAME.fullmatch(display) or stored.casefold()!=display.casefold():
                raise ValueError("unsupported table name")
            if stored.casefold()!=name.casefold():continue
            if bindings:raise ValueError("ambiguous selected table")
            ref=table.get("ref","");x1,y1,x2,y2=rectangle(ref)
            head=bounded_int(table.get("headerRowCount","1"),0,1)
            total=bounded_int(table.get("totalsRowCount","0"),0,1)
            if head+total>y2-y1+1:raise ValueError("invalid table row roles")
            containers=table.findall(tag(S,"tableColumns"))
            if len(containers)!=1:raise ValueError("ambiguous table columns")
            cols=list(containers[0])
            if len(cols)!=x2-x1+1 or len(cols)>256 or bounded_int(containers[0].get("count"),1,256)!=len(cols):
                raise ValueError("table column count mismatch")
            names=[];ids=set()
            for c in cols:
                n=c.get("name","")
                if c.tag!=tag(S,"tableColumn") or not n or len(n)>256:
                    raise ValueError("invalid declared column name")
                ident=bounded_int(c.get("id"),1,2**31-1)
                if ident in ids or n.casefold() in {s.casefold() for s in names}:raise ValueError("duplicate table column")
                ids.add(ident);names.append(n)
            # No raw business column labels are returned. Exact order and text are
            # independently hashed; no formula or table-filter equivalence claim.
            digest=hashlib.sha256(json.dumps(names,ensure_ascii=False,separators=(",",":")).encode("utf8")).hexdigest()
            bindings.append({"range":ref,"column_count":len(names),"header_rows":head,"totals_rows":total,
                             "rows":y2-y1+1,"column_names_sha256":digest})
        return bindings[0] if bindings else None


def compare(approved,received,sheet,name):
    a,b=read(approved,sheet,name),read(received,sheet,name)
    if a is None:raise ValueError("selected approved table unavailable")
    def status(k):return "missing" if b is None else "same" if a[k]==b[k] else "changed"
    return {"scope":"selected_xlsx_table_declared_binding","matches":a==b,"table_present":b is not None,
            "range_status":status("range"),"column_status":status("column_names_sha256"),
            "row_role_status":"missing" if b is None else "same" if (a["header_rows"],a["totals_rows"])==(b["header_rows"],b["totals_rows"]) else "changed",
            "reference":a,"delivery":b}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--sheet",required=True);p.add_argument("--table",required=True)
    a=p.parse_args()
    try:r=compare(a.approved,a.received,a.sheet,a.table)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"table binding review unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])

if __name__=="__main__":raise SystemExit(main())
