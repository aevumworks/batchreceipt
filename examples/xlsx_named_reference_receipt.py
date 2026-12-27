"""Read-only selected XLSX name and worksheet-scope binding declaration comparison."""
import argparse
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import BadZipFile, ZipFile

from examples.xlsx_merge_receipt import MAX_FILE, MAX_EXPANDED, S, tag, xml, selected_worksheet

NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_.]{0,127}")
DIRECT = re.compile(r"(?:'((?:[^']|'')+)'|([A-Za-z_][A-Za-z0-9_.]*))!\$([A-Z]{1,3})\$([1-9][0-9]{0,6})(?::\$([A-Z]{1,3})\$([1-9][0-9]{0,6}))?")


def target(value, sheets):
    m=DIRECT.fullmatch(value or "")
    if not m:
        raise ValueError("outside direct absolute local range scope")
    quoted,bare,c1,r1,c2,r2=m.groups()
    sheet=(quoted.replace("''","'") if quoted is not None else bare)
    names=[n for n in sheets if n.casefold()==sheet.casefold()]
    if len(names)!=1 or any(c in sheet for c in "[]:"):
        raise ValueError("unsupported sheet reference")
    def col(chars):
        n=0
        for c in chars:
            n=n*26+ord(c)-64
        return n
    c2=c2 or c1; r2=r2 or r1
    if not (1<=col(c1)<=col(c2)<=16384 and 1<=int(r1)<=int(r2)<=1048576):
        raise ValueError("out-of-bounds reference")
    return {"sheet":names[0],"cells":[c1+r1,c2+r2]}


def read(path,sheet,name):
    path=Path(path)
    if not path.is_file() or path.stat().st_size>MAX_FILE or not NAME.fullmatch(name) or name.lower().startswith("_xlnm."):
        raise ValueError("expected trusted small workbook and explicit ordinary ASCII name")
    with ZipFile(path) as archive:
        info=archive.infolist()
        if len(info)>1000 or len({i.filename for i in info})!=len(info) or sum(i.file_size for i in info)>MAX_EXPANDED:
            raise ValueError("ambiguous or oversized workbook")
        book=xml(archive,"xl/workbook.xml")
    if book.tag!=tag(S,"workbook"):
        raise ValueError("unsupported workbook")
    sheets=[el.get("name") for el in book.findall(f"{tag(S,'sheets')}/{tag(S,'sheet')}")]
    if any(not s for s in sheets) or len({s.casefold() for s in sheets})!=len(sheets) or sheet not in sheets:
        raise ValueError("ambiguous or unavailable sheet")
    containers=book.findall(tag(S,"definedNames"))
    if len(containers)>1:
        raise ValueError("ambiguous defined name container")
    bindings={}
    if containers:
        for element in containers[0]:
            stored=element.get("name") or ""
            if stored.casefold()!=name.casefold():
                continue
            if not stored.isascii():
                raise ValueError("unsupported non-ASCII name spelling")
            scope=element.get("localSheetId")
            if element.tag!=tag(S,"definedName") or len(element):
                raise ValueError("unsupported binding")
            if scope is not None and (len(scope)>7 or not re.fullmatch("0|[1-9][0-9]*",scope) or not 0<=int(scope)<len(sheets)):
                raise ValueError("invalid local scope")
            owner=sheets[int(scope)] if scope is not None else None
            if owner is not None and owner != sheet:
                continue
            kind="local" if owner is not None else "global"
            if kind in bindings:
                raise ValueError("ambiguous selected name")
            bindings[kind]=target(element.text,sheets)
    if not bindings:
        raise ValueError("selected name unavailable")
    kind="local" if "local" in bindings else "global"
    for checked_sheet in {sheet,*(row["sheet"] for row in bindings.values())}:
        selected_worksheet(path,checked_sheet)
    return {"bindings":bindings,"effective_scope":kind,"effective_target":bindings[kind]}


def compare(approved,delivered,sheet,name):
    a,b=read(approved,sheet,name),read(delivered,sheet,name)
    return {"selected_sheet":sheet,"selected_name":name,"matches":a==b,"same_effective_target":a["effective_target"]==b["effective_target"],
            "same_effective_scope":a["effective_scope"]==b["effective_scope"],"reference":a,"delivery":b}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True)
    p.add_argument("--name",required=True)
    a=p.parse_args(argv)
    try:
        result=compare(a.approved,a.delivered,a.sheet,a.name)
    except (OSError,ValueError,KeyError,TypeError,RuntimeError,BadZipFile,ET.ParseError):
        p.exit(2,"named reference review unavailable\n")
    print(json.dumps(result,sort_keys=True))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
