"""Replay a fictional spreadsheet delivery with independent cell and folder receipts."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from xlsx_formula_cache_receipt import review

CONTRACT = [
    {"kind":"literal","sheet":"Data","cell":"A1","value":2},
    {"kind":"literal","sheet":"Data","cell":"A2","value":3},
    {"sheet":"Data","cell":"B1","formula":"=SUM(A1:A2)","value":5},
]


def call(pack, *args, expected=0):
    proc = subprocess.run([sys.executable,"-m","packreceipt",*map(str,args)],
                          cwd=pack,capture_output=True,text=True)
    if proc.returncode != expected:
        raise RuntimeError(f"Unexpected PackReceipt exit {proc.returncode}")


def build(folder, input_value):
    import xlsxwriter
    folder.mkdir()
    with xlsxwriter.Workbook(folder/"report.xlsx") as w:
        sheet = w.add_worksheet("Data")
        sheet.write_number("A1",input_value)
        sheet.write_number("A2",3)
        sheet.write_formula("B1","=SUM(A1:A2)",None,5)
    (folder/"guide.txt").write_text("Fictional report guide",encoding="utf-8")


def replay(pack):
    result = {}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        good, stale = root/"good", root/"stale"
        build(good,2);build(stale,20)
        for name,stage,source,include_guide,wanted_cell,wanted_pack in [
            ("correct",good,good,True,True,0),
            ("stale_before_snapshot",stale,stale,True,False,0),
            ("guide_omitted_in_transfer",good,good,False,True,1),
            ("report_replaced_in_transfer",good,stale,True,False,1),
        ]:
            manifest = root/f"{name}-sender.json"
            call(pack,"scan",stage,"--out",manifest)
            # Closed synthetic archive: only the explicitly listed files.
            archive,received = root/f"{name}.zip",root/f"{name}-received"
            with ZipFile(archive,"w") as z:
                z.write(source/"report.xlsx","report.xlsx")
                if include_guide:z.write(stage/"guide.txt","guide.txt")
            with ZipFile(archive) as z:
                if z.testzip() is not None: raise RuntimeError("fixture archive CRC mismatch")
                z.extractall(received)
            producer = review(stage/"report.xlsx",CONTRACT)["matched"]
            cell = review(received/"report.xlsx",CONTRACT)["matched"]
            report = root/f"{name}.json"
            call(pack,"verify",manifest,received,"--html",root/f"{name}.html","--json",report,expected=wanted_pack)
            counts=json.loads(report.read_text(encoding="utf-8"))["counts"]
            if cell != wanted_cell or producer != (stage == good):
                raise RuntimeError("Unexpected cell receipt")
            result[name]={"producer_cell_contract":producer,"archive_crc_ok":True,
                          "received_cell_contract":cell,"pack_exit":wanted_pack,"pack_counts":counts}
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--packreceipt-root",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(replay(a.packreceipt_root.resolve()),indent=2))
