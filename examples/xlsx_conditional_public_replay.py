"""Calibrate the declaration receipt against the pinned public XlsxWriter example."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import warnings
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from examples.xlsx_declaration_receipt import compare

SOURCE_SHA256="4df20d8f44259c986cb40feb352db5dd2f8eafb207bd8a66bdf3ad1a8a92b710"
SOURCE_COMMIT="2150df837dd62a619ee24eb6555a457a2f974243"

def x14_count(path):
    with ZipFile(path) as z:
        root=ET.fromstring(z.read("xl/worksheets/sheet8.xml"))
    return sum(n.tag=="{http://schemas.microsoft.com/office/spreadsheetml/2009/9/main}cfRule" for n in root.iter())

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source",type=Path)
    a=p.parse_args()
    with a.source.open("rb") as f:source=f.read(64*1024+1)
    if len(source)>64*1024 or sha256(source).hexdigest()!=SOURCE_SHA256:
        p.exit(2,"pinned public example required\n")
    import pandas as pd
    import openpyxl
    import xlsxwriter
    with tempfile.TemporaryDirectory(prefix="public-conditional-") as temp:
        root=Path(temp);program=root/"conditional_format.py";program.write_bytes(source)
        subprocess.run([sys.executable,"-B",str(program)],cwd=root,check=True,timeout=30)
        approved=root/"conditional_format.xlsx";delivered=root/"roundtrip.xlsx"
        pin=sha256(approved.read_bytes()).hexdigest()
        with warnings.catch_warnings(record=True) as observed:
            warnings.simplefilter("always")
            book=openpyxl.load_workbook(approved);book.save(delivered);book.close()
        messages=sorted(set(str(w.message) for w in observed))
        checks=[]
        for sheet in pd.ExcelFile(approved).sheet_names:
            pd.testing.assert_frame_equal(pd.read_excel(approved,sheet_name=sheet),pd.read_excel(delivered,sheet_name=sheet))
            self_report,self_code=compare(approved,approved,sheet,["conditional-rule"],approved_sha256=pin)
            round_report,round_code=compare(approved,delivered,sheet,["conditional-rule"],approved_sha256=pin)
            checks.append({"sheet":sheet,"data_equal":True,"self_review":self_report["review"],"roundtrip_review":round_report["review"]})
        print(json.dumps({"source_commit":SOURCE_COMMIT,"source_sha256":SOURCE_SHA256,
                          "xlsxwriter":xlsxwriter.__version__,"openpyxl":openpyxl.__version__,"pandas":pd.__version__,
                          "sheets":checks,"extension_rule_counts":{"approved":x14_count(approved),"roundtrip":x14_count(delivered)},
                          "parser_warnings":messages},indent=2,sort_keys=True))
if __name__=="__main__": main()
