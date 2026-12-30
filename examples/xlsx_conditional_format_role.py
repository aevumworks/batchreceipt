"""Compare raw serial and narrowly selected custom number-format roles."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from zipfile import BadZipFile

from examples.xlsx_merge_receipt import S,tag,selected_worksheet
from examples.xlsx_number_format_receipt import observe
from examples.xlsx_declaration_receipt import snapshot

FORMATS={
    "[>=1][h]:mm;[<1]0.00":"elapsed",
    "[<1]0.00;[>=1][h]:mm":"elapsed",
    "[>=1]h:mm;[<1]0.00":"clock",
    "[<1]0.00;[>=1]h:mm":"clock",
}


def selected_role(value,code):
    # Only these explicit disjoint, exhaustive clauses and nonnegative
    # quarter-day serials: do not guess general Excel format semantics.
    if code not in FORMATS or not value.is_finite() or not Decimal(0)<=value<=366 or value*4!=(value*4).to_integral_value():
        raise ValueError("unsupported conditional-format fixture scope")
    return "numeric" if value<1 else FORMATS[code]


def capture(path,sheet,cells):
    declarations=observe(path,sheet,cells)
    page=selected_worksheet(path,sheet)
    result={}
    for cell in page.findall(f"{tag(S,'sheetData')}/{tag(S,'row')}/{tag(S,'c')}"):
        addr=cell.get("r")
        if addr not in declarations:continue
        d=declarations[addr]
        if d["base"]!={"builtin_id":0} or d["apply_number_format"] not in (None,"1","true"):
            raise ValueError("unsupported base or apply declaration")
        code=d["direct"].get("custom_code")
        value=Decimal(cell.find(tag(S,"v")).text)
        result[addr]=(value,selected_role(value,code),d)
    return result


def review(approved,received,sheet,cells,pin):
    with tempfile.TemporaryDirectory(prefix="numformat-role-") as tmp:
        a,b=Path(tmp)/"a.xlsx",Path(tmp)/"b.xlsx"
        da=snapshot(approved,a)
        if da!=pin:raise ValueError("approved digest")
        db=snapshot(received,b)
        x,y=capture(a,sheet,cells),capture(b,sheet,cells)
    out=[]
    for cell in sorted(x):
        v,role,fmt=x[cell];w,other,otherfmt=y[cell]
        out.append({"cell":cell,"serial_matches":v==w,"selected_role_matches":role==other,
                    "literal_declaration_matches":fmt==otherfmt,"approved_role":role,"received_role":other})
    return {"scope":"selected_quarter_day_serial_and_declared_role_only",
            "matches":all(r["serial_matches"] and r["selected_role_matches"] for r in out),
            "approved_sha256":da,"delivered_sha256":db,"cells":out,"rendered_display_verified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("received",type=Path)
    p.add_argument("--sheet",required=True);p.add_argument("--cell",action="append",required=True)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:r=review(a.approved,a.received,a.sheet,a.cell,a.require_approved_sha256)
    except (OSError,ValueError,ArithmeticError,RuntimeError,KeyError,TypeError,BadZipFile,ET.ParseError):
        p.exit(2,"conditional format role evidence unavailable\n")
    print(json.dumps(r,sort_keys=True));return int(not r["matches"])


if __name__=="__main__":raise SystemExit(main())
