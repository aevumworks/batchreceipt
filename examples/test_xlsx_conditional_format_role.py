import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from examples.xlsx_conditional_format_role import review,selected_role

A="[>=1][h]:mm;[<1]0.00";B="[<1]0.00;[>=1][h]:mm";CLOCK="[>=1]h:mm;[<1]0.00"
S="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class FormatRoleTests(unittest.TestCase):
    def test_narrow_role_model(self):
        for v in (0,.5,.75,1,1.25,2.5):
            self.assertEqual(selected_role(Decimal(v),A),selected_role(Decimal(v),B))
            self.assertEqual(selected_role(Decimal(v),A),"numeric" if v<1 else "elapsed")
        for v,code in ((Decimal(-1),A),(Decimal("0.1"),A),(Decimal(1),"General")):
            with self.assertRaises(ValueError):selected_role(v,code)

    @unittest.skipUnless(all(importlib.util.find_spec(x) for x in ("openpyxl","xlsxwriter","python_calamine")),
                         "native writer and two readers required")
    def test_native_conditional_section_order(self):
        import openpyxl,xlsxwriter
        from python_calamine import CalamineWorkbook
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);a=root/"a.xlsx"
            values=[0,.5,.75,1,1.25,2.5]
            with xlsxwriter.Workbook(a) as w:
                s=w.add_worksheet("Report")
                fmt=w.add_format({"num_format":A});num=w.add_format({"num_format":"0.00"});hrs=w.add_format({"num_format":"[h]:mm"})
                for i,v in enumerate(values):
                    for col,f in enumerate((fmt,num,hrs)):s.write_number(i,col,v,f)
            pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for label,code in (("a",A),("b",B),("clock",CLOCK)):
                path=root/(label+".xlsx")
                if path!=a:
                    with ZipFile(a) as src,ZipFile(path,"w") as dst:
                        for name in src.namelist():
                            raw=src.read(name)
                            if name=="xl/styles.xml":
                                doc=ET.fromstring(raw)
                                matches=[v for v in doc.iter(S+"numFmt") if v.get("formatCode")==A]
                                self.assertEqual(len(matches),1);matches[0].set("formatCode",code);raw=ET.tostring(doc,encoding="utf8")
                            dst.writestr(name,raw)
                    with ZipFile(a) as src,ZipFile(path) as dst:
                        self.assertEqual([name for name in src.namelist() if src.read(name)!=dst.read(name)],["xl/styles.xml"])
                wb=openpyxl.load_workbook(path,read_only=True)
                opened=list(wb["Report"].values);wb.close()
                cal=CalamineWorkbook.from_path(path)
                loaded=cal.get_sheet_by_name("Report").to_python();cal.close()
                types=lambda rows:[type(row[0]).__name__ for row in rows]
                self.assertEqual(types(opened),{"a":["timedelta"]*6,"b":["int","float","float","int","float","float"],
                                              "clock":["time"]*3+["datetime"]*3}[label])
                self.assertEqual(types(loaded),["float"]*6)
                for i,v in enumerate(values):
                    self.assertEqual(opened[i][1],v);self.assertEqual(loaded[i][1],v)
                    self.assertEqual(opened[i][2].total_seconds(),v*86400);self.assertEqual(loaded[i][2].total_seconds(),v*86400)
                result=review(a,path,"Report",[f"A{i}" for i in range(1,7)],pin)
                self.assertEqual(result["matches"],label!="clock")
                self.assertTrue(all(r["serial_matches"] for r in result["cells"]))
                self.assertEqual(sum(not r["selected_role_matches"] for r in result["cells"]),3 if label=="clock" else 0)
                self.assertEqual(sum(not r["literal_declaration_matches"] for r in result["cells"]),0 if label=="a" else 6)
                cmd=[sys.executable,"-O","-S","-B","-m","examples.xlsx_conditional_format_role",
                     str(a),str(path),"--sheet","Report","--require-approved-sha256",pin]
                for i in range(1,7):cmd.extend(["--cell",f"A{i}"])
                p=subprocess.run(cmd,capture_output=True,timeout=10)
                self.assertEqual(p.returncode,int(label=="clock"),p.stderr)
                self.assertEqual(json.loads(p.stdout),result)
            self.assertEqual(hashlib.sha256(a.read_bytes()).hexdigest(),pin)
