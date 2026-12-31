"""Compare extracted cells with an independently approved ordered text matrix."""
import argparse
from contextlib import redirect_stdout
import sys
import json
from pathlib import Path
import unicodedata

MAX_CELLS=10000
MAX_BYTES=8*1024*1024

def presentation_only(value):
    # Do not normalize Latin identifiers, digits, whitespace or arbitrary Unicode.
    return "".join(unicodedata.normalize("NFKC", c) if
                   0xFB50<=ord(c)<=0xFDFF or 0xFE70<=ord(c)<=0xFEFC else c
                   for c in value)

def matrix(value):
    if type(value) is not list or not value or any(type(row) is not list for row in value):
        raise ValueError("ordered nonempty cell rows required")
    width=len(value[0])
    if not width or len(value)*width>MAX_CELLS or any(len(row)!=width for row in value):
        raise ValueError("bounded rectangular matrix required")
    if any(c is not None and (type(c) is not str or len(c)>4096) for row in value for c in row):
        raise ValueError("bounded literal strings or null required")
    return len(value),width

def review(expected, observed, allow_arabic_presentation=False):
    a,b=matrix(expected),matrix(observed)
    if any(c is None for row in expected for c in row):
        raise ValueError("approved cells must be explicit strings")
    differences=[]
    if a==b:
        for i,row in enumerate(expected):
            for j,wanted in enumerate(row):
                got=observed[i][j]
                if got!=wanted and not (allow_arabic_presentation and isinstance(got,str)
                                         and presentation_only(got)==wanted):
                    differences.append([i,j])
    return {"expected_shape":list(a),"observed_shape":list(b),"shape_matches":a==b,
            "different_cells":differences,"matched":a==b and not differences}

def capture(path,page_index,table_index):
    import pymupdf
    with Path(path).open("rb") as source:
        raw=source.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("PDF byte cap exceeded")
    with pymupdf.open(stream=raw,filetype="pdf") as pdf:
        if not 0<=page_index<len(pdf):raise ValueError("page outside document")
        page=pdf[page_index]
        with redirect_stdout(sys.stderr):
            result=page.find_tables()
        if result is None or not 0<=table_index<len(result.tables):raise ValueError("table unavailable")
        table=result.tables[table_index]
        return table.extract(),[[page.get_textbox(c) if c is not None else None for c in row.cells] for row in table.rows]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("pdf",type=Path)
    p.add_argument("--page",type=int,required=True);p.add_argument("--table",type=int,required=True)
    p.add_argument("--allow-arabic-presentation",action="store_true")
    a=p.parse_args(argv)
    try:
        with a.approved.open("rb") as source: raw=source.read(MAX_BYTES+1)
        if len(raw)>MAX_BYTES: raise ValueError("matrix byte cap exceeded")
        approved=json.loads(raw); t,c=capture(a.pdf,a.page,a.table)
        result={"table":review(approved,t,a.allow_arabic_presentation),
                "cell_rectangle":review(approved,c,a.allow_arabic_presentation)}
    except Exception as exc:
        print(json.dumps({"status":"unavailable","reason":type(exc).__name__}));return 2
    print(json.dumps(result,sort_keys=True));return 0 if result["table"]["matched"] else 1

if __name__=="__main__":raise SystemExit(main())
