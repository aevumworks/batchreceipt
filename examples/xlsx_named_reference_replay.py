"""Synthetic XLSX: equal worksheet XML and formula cache can hide a changed name."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from examples.xlsx_named_reference_receipt import compare

CASES = {
    "approved": ("$B$2", None),
    "wrong_global": ("$B$3", None),
    "wrong_local": ("$B$2", "$B$3"),
    "same_target_local": ("$B$2", "$B$2"),
}


def replay(office=None):
    import openpyxl
    import xlsxwriter
    with tempfile.TemporaryDirectory(prefix="xlsx-names-") as tmp:
        root=Path(tmp)
        paths={}
        for case,(global_target,local_target) in CASES.items():
            path=root/(case+".xlsx")
            paths[case]=path
            with xlsxwriter.Workbook(path) as workbook:
                summary=workbook.add_worksheet("Summary")
                data=workbook.add_worksheet("Data")
                data.write("B2",10)
                data.write("B3",20)
                workbook.define_name("ApprovedTotal","=Data!"+global_target)
                if local_target is not None:
                    workbook.define_name("Summary!ApprovedTotal","=Data!"+local_target)
                summary.write_formula("B2","=ApprovedTotal",None,10)
        def inspect(path):
            formula=openpyxl.load_workbook(path)
            cache=openpyxl.load_workbook(path,data_only=True)
            try:
                row={"formula":formula["Summary"]["B2"].value,"cache":cache["Summary"]["B2"].value,
                     "global":list(formula.defined_names["ApprovedTotal"].destinations)}
                local=formula["Summary"].defined_names.get("ApprovedTotal")
                row["local"]=None if local is None else list(local.destinations)
                selected=row["global"] if local is None else row["local"]
                assert len(selected)==1
                target_sheet,cell=selected[0]
                row["direct_target_value"]=formula[target_sheet][cell.replace("$","")].value
                return row
            finally:
                formula.close()
                cache.close()
        def sheet_hashes(path):
            with ZipFile(path) as z:
                return {n:hashlib.sha256(z.read(n)).hexdigest()
                        for n in z.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")}
        before={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()}
        original_sheets=sheet_hashes(paths["approved"])
        cases={}
        for key,path in paths.items():
            result=compare(paths["approved"],path,"Summary","ApprovedTotal")
            cases[key]={**inspect(path),"same_sheet_xml":sheet_hashes(path)==original_sheets,
                        "same_declaration":result["matches"],"same_effective_target":result["same_effective_target"],
                        "same_effective_scope":result["same_effective_scope"]}
        result={"xlsxwriter":xlsxwriter.__version__,"openpyxl":openpyxl.__version__,"cases":cases}
        if office is not None:
            out=root/"converted"
            out.mkdir()
            argv=[office,"-env:UserInstallation="+(root/"office-profile").as_uri(),"--headless",
                  "--convert-to","xlsx","--outdir",str(out),*map(str,paths.values())]
            cache_dir=root/"office-cache"
            cache_dir.mkdir()
            subprocess.run(argv,check=True,capture_output=True,timeout=180,env={**os.environ,"XDG_CACHE_HOME":str(cache_dir)})
            result["office_import_export"]={"version":subprocess.check_output([office,"--version"],text=True).strip(),
                                            "cases":{k:inspect(out/p.name) for k,p in paths.items()}}
        assert before=={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in paths.items()}
        result["source_unchanged"]=True
        return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-office",action="store_true",help="optional actual local LibreOffice import/export (not forced recalculation)")
    args=parser.parse_args()
    office=shutil.which("soffice") if args.with_office else None
    if args.with_office and not office:
        parser.error("soffice not installed")
    print(json.dumps(replay(office),indent=2,sort_keys=True))
