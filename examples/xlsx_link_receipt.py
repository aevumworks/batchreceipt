"""Compare literal cell labels and stored hyperlink destinations by explicit row ID."""
import argparse
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

MAX_FILE=8*1024*1024
MAX_EXPANDED=64*1024*1024
MAX_ROWS=10000


def literal(cell):
    if (cell.data_type not in ("s","inlineStr") or not isinstance(cell.value,str)
            or not cell.value or len(cell.value)>4096):
        raise ValueError("expected nonempty literal text cells")
    return cell.value


def read(path,sheet,key_col,link_col,first,last):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException
    if (not path.is_file() or path.stat().st_size>MAX_FILE or not 1<=first<=last<=1048576
            or last-first+1>MAX_ROWS or key_col==link_col
            or not 1<=key_col<=16384 or not 1<=link_col<=16384):
        raise ValueError("unsupported workbook scope")
    with ZipFile(path) as archive:
        infos=archive.infolist()
        if len(infos)>1000 or sum(info.file_size for info in infos)>MAX_EXPANDED:
            raise ValueError("workbook exceeds review budget")
    try:
        book=load_workbook(path,read_only=False,data_only=False,keep_links=False)
    except InvalidFileException as exc:
        raise ValueError("unsupported workbook") from exc
    try:
        page=book[sheet]
        result={}
        for row in range(first,last+1):
            key,link=page.cell(row,key_col),page.cell(row,link_col)
            if key.value is None and link.value is None and link.hyperlink is None:
                continue
            ident=literal(key)
            label=literal(link)
            if ident in result:
                raise ValueError("duplicate row identifier")
            dest=None
            if link.hyperlink is not None:
                target,location=link.hyperlink.target,link.hyperlink.location
                if (not (target or location) or any(v is not None and
                        (not isinstance(v,str) or len(v)>8192) for v in (target,location))):
                    raise ValueError("unsupported hyperlink destination")
                dest=(target,location)
            result[ident]=(row,label,dest)
        return result
    finally:
        book.close()


def compare(source,delivered):
    if not any(v[2] is not None for v in source.values()):
        raise ValueError("reference has no explicit stored hyperlinks")
    issues=[]
    for k,(row,label,dest) in source.items():
        if k not in delivered:
            issues.append({"reference_row":row,"status":"missing_row"})
            continue
        other,new_label,new_dest=delivered[k]
        fields=[]
        if label!=new_label:
            fields.append("cell_label")
        if dest is None or new_dest is None:
            if dest!=new_dest:
                fields.append("hyperlink_presence")
        else:
            fields.extend(field for field,a,b in zip(("target","location"),dest,new_dest) if a!=b)
        if fields:
            issues.append({"reference_row":row,"delivered_row":other,"status":"changed","fields":fields})
    issues.extend({"delivered_row":v[0],"status":"unexpected_row"}
                  for k,v in delivered.items() if k not in source)
    return {"reference_rows":len(source),"delivered_rows":len(delivered),
            "matches":not issues,"issues":issues}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path)
    p.add_argument("delivered",type=Path)
    p.add_argument("--sheet",required=True)
    p.add_argument("--key-column",type=int,required=True)
    p.add_argument("--link-column",type=int,required=True)
    p.add_argument("--first-row",type=int,required=True)
    p.add_argument("--last-row",type=int,required=True)
    a=p.parse_args(argv)
    try:
        args=(a.sheet,a.key_column,a.link_column,a.first_row,a.last_row)
        result=compare(read(a.approved,*args),read(a.delivered,*args))
    except (OSError,ValueError,KeyError,TypeError,ImportError,BadZipFile,SyntaxError,RuntimeError):
        p.exit(2,"unable to verify stored workbook link destinations\n")
    print(json.dumps(result,indent=2))
    return int(not result["matches"])


if __name__=="__main__":
    raise SystemExit(main())
