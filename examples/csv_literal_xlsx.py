"""Create or independently review a one-sheet literal-text XLSX from pinned UTF-8 CSV."""
import argparse,csv,hashlib,json,os,re,stat,tempfile
from itertools import zip_longest
from pathlib import Path
from zipfile import ZipFile

from examples.xlsx_batch_review import ordinary
MAX_BYTES=32*1024*1024
MAX_EXPANDED=128*1024*1024
MAX_ROWS=100_000
MAX_COLS=128
MAX_CELLS=1_000_000
SHEET="Data"
# Microsoft Excel documented per-cell LF limit; separate from stored text.
EXCEL_LF_LIMIT=253
EXCEL_LF_DETAIL_LIMIT=16
# openpyxl does not independently decode every SpreadsheetML Xstring form.
# Until a second semantic reader is calibrated, refuse ambiguous source fields.
XSTRING_LIKE=re.compile(r"_[xX][0-9A-Fa-f]{4}_")

class Difference(ValueError):pass
class UnsupportedXstring(ValueError):pass

def snapshot(source,target):
    initial=ordinary(source)
    h=hashlib.sha256();n=0
    with source.open("rb") as inp,target.open("xb") as out:
        before=os.fstat(inp.fileno())
        if not stat.S_ISREG(before.st_mode) or not os.path.samestat(initial,before) or before.st_size>MAX_BYTES:
            raise ValueError("ordinary bounded input required")
        while True:
            data=inp.read(65536)
            if not data:break
            n+=len(data)
            if n>MAX_BYTES:raise ValueError("input byte budget")
            h.update(data);out.write(data)
        after=os.fstat(inp.fileno())
    if (n!=before.st_size or (after.st_size,after.st_mtime_ns,after.st_ctime_ns)!=(before.st_size,before.st_mtime_ns,before.st_ctime_ns)):
        raise ValueError("input changed during snapshot")
    return h.hexdigest()

def csv_rows(path):
    width=None;count=0
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        for row in csv.reader(f,strict=True):
            count+=1
            if width is None:width=len(row)
            if not 1<=width<=MAX_COLS or len(row)!=width or count>MAX_ROWS or count*width>MAX_CELLS:
                raise ValueError("nonempty rectangular bounded CSV required")
            if any(len(v.encode("utf-16-le"))//2>32767 or any(ord(c)<32 and c not in "\t\n\r" or ord(c) in (0xfffe,0xffff) for c in v) for v in row):
                raise ValueError("unsupported cell text")
            if any("\r" in v or XSTRING_LIKE.search(v) for v in row):
                raise UnsupportedXstring("unsupported literal spreadsheet escape boundary")
            yield row
    if not count:raise ValueError("empty CSV")

def archive_bound(path):
    if path.stat().st_size>MAX_BYTES:raise ValueError("workbook byte budget")
    with ZipFile(path) as z:
        info=z.infolist()
        if len(info)>1000 or len({i.filename for i in info})!=len(info) or sum(i.file_size for i in info)>MAX_EXPANDED:
            raise ValueError("unsupported workbook archive")

def check(snapshot_csv,workbook,*,lf_stats=None):
    from openpyxl import load_workbook
    archive_bound(workbook)
    b=load_workbook(workbook,read_only=True,data_only=False,keep_links=False)
    try:
        if b.sheetnames!=[SHEET]:raise Difference("expected exactly one Data sheet")
        sheet=b[SHEET]
        # Declared dimensions are not proof that every physical row exists.
        sheet.reset_dimensions()
        sentinel=object();rows=0;cols=0
        for expected,observed in zip_longest(csv_rows(snapshot_csv),sheet.iter_rows(),fillvalue=sentinel):
            if expected is sentinel or observed is sentinel or len(expected)!=len(observed):
                raise Difference("row shape mismatch")
            if any(c.data_type not in ("s","inlineStr") or c.value!=v for c,v in zip(observed,expected)):
                raise Difference("literal cell mismatch")
            if lf_stats is not None:
                for j,v in enumerate(expected,1):
                    n=v.count("\n")
                    lf_stats["max_line_feeds"]=max(lf_stats["max_line_feeds"],n)
                    if n>EXCEL_LF_LIMIT:
                        lf_stats["cells_over_limit"]+=1
                        if len(lf_stats["first_over_limit_cells"])<EXCEL_LF_DETAIL_LIMIT:
                            lf_stats["first_over_limit_cells"].append({"row":rows+1,"column":j,"line_feeds":n})
            rows+=1;cols=len(expected)
        return rows,cols
    finally:b.close()

def write(snapshot_csv,workbook,root):
    import xlsxwriter
    with xlsxwriter.Workbook(workbook,{"constant_memory":True,"tmpdir":str(root)}) as book:
        sheet=book.add_worksheet(SHEET)
        for i,row in enumerate(csv_rows(snapshot_csv)):
            for j,v in enumerate(row):
                if sheet.write_string(i,j,v)!=0:raise ValueError("cell write refused")

def operate(mode,source,output,pin,*,excel_lf_diagnostic=False):
    source=Path(source);output=Path(output)
    if type(excel_lf_diagnostic) is not bool:raise ValueError("expected diagnostic flag")
    lf_stats={"documented_limit_per_cell":EXCEL_LF_LIMIT,"max_line_feeds":0,"cells_over_limit":0,"first_over_limit_cells":[]} if excel_lf_diagnostic else None
    if mode not in ("write","verify") or not isinstance(pin,str) or not re.fullmatch("[0-9a-f]{64}",pin) or output.suffix.lower()!=".xlsx":
        raise ValueError("expected pinned CSV and XLSX path")
    if mode=="write":
        ordinary(output.parent,True)
        if output.exists() or output.is_symlink():raise FileExistsError("new target required")
        temp_parent=output.parent
    else:temp_parent=None
    with tempfile.TemporaryDirectory(prefix=".literal-xlsx-",dir=temp_parent) as tmp:
        root=Path(tmp);src=root/"source.csv";workbook=root/"output.xlsx"
        digest=snapshot(source,src)
        if digest!=pin:raise ValueError("CSV SHA-256 differs")
        if mode=="write":
            write(src,workbook,root)
            rows,cols=check(src,workbook,lf_stats=lf_stats)
            h=hash_file(workbook)
            # Same-directory hard link publishes already verified bytes
            # exclusively. Never overwrite or fall back to a partial copy.
            os.link(workbook,output)
        else:
            h=snapshot(output,workbook)
            rows,cols=check(src,workbook,lf_stats=lf_stats)
        result={"matches":True,"mode":mode,"csv_sha256":digest,"xlsx_sha256":h,"sheet":SHEET,
                "rows":rows,"columns":cols,"literal_cells":rows*cols,"existing_output_overwritten":False}
        if lf_stats is not None:
            result["excel_lf_diagnostic"]=dict(lf_stats,within_documented_limit=lf_stats["cells_over_limit"]==0,locations_truncated=lf_stats["cells_over_limit"]>EXCEL_LF_DETAIL_LIMIT)
        return result

def hash_file(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        while chunk:=f.read(65536):h.update(chunk)
    return h.hexdigest()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("mode",choices=("write","verify"))
    p.add_argument("csv",type=Path);p.add_argument("xlsx",type=Path)
    p.add_argument("--require-csv-sha256",required=True)
    p.add_argument("--excel-lf-diagnostic",action="store_true",help="report documented Excel line-feed compatibility separately; no change to literal acceptance")
    a=p.parse_args(argv)
    try:r=operate(a.mode,a.csv,a.xlsx,a.require_csv_sha256,excel_lf_diagnostic=a.excel_lf_diagnostic)
    except Difference:
        print(json.dumps({"matches":False,"mode":a.mode,"reason":"literal comparison differs"},sort_keys=True));return 1
    except UnsupportedXstring:
        p.exit(2,"unsupported literal spreadsheet escape boundary: embedded carriage return or escape-shaped text; no normalization performed\n")
    except Exception:
        # Reader/writer errors can include source values; keep the CLI receipt private.
        p.exit(2,"conversion or review unavailable; check input, pin, supported filesystem and reader/writer dependencies\n")
    print(json.dumps(r,sort_keys=True));return 0
if __name__=="__main__":raise SystemExit(main())
