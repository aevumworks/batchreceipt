import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from examples.xlsx_formula_declaration_receipt import SCHEMA,plan,review,sha


class FormulaPlanTests(unittest.TestCase):
    def test_pin_duplicate_and_coordinate(self):
        data={"schema":SCHEMA,"sheet":"Data","cells":[{"cell":"A1","formula":"SUM(B1:B2)"}]}
        a=json.dumps(data).encode();self.assertEqual(plan(a,sha(a))[1]["A1"],"SUM(B1:B2)")
        with self.assertRaises(ValueError):plan(a,"0"*64)
        data["cells"].append(data["cells"][0]);b=json.dumps(data).encode()
        with self.assertRaises(ValueError):plan(b,sha(b))
        data["cells"]=[{"cell":"XFE1","formula":"1+1"}];b=json.dumps(data).encode()
        with self.assertRaises(ValueError):plan(b,sha(b))


@unittest.skipUnless(importlib.util.find_spec("xlsxwriter"),"optional native XlsxWriter")
class NativeFormulaTests(unittest.TestCase):
    def test_actual_future_prefix_and_literal_independence(self):
        from examples.xlsx_future_formula_replay import source,approved,CASES,replay
        from examples.xlsx_merge_receipt import S,tag
        native=replay();self.assertEqual([x["status"] for x in native["cases"]],
          ["matched","different","matched","different","different","matched","different"])
        with TemporaryDirectory() as d:
            root=Path(d);a=root/"native.xlsx";b=root/"explicit.xlsx";c=root/"shared.xlsx";p=root/"plan.json"
            raw=approved();p.write_bytes(raw);pin=sha(raw)
            source(a,[f for _,f,_ in CASES]);source(b,[e for _,_,e in CASES])
            before={x:x.read_bytes() for x in (a,b)}
            for path,code in ((a,1),(b,0)):
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.xlsx_formula_declaration_receipt",
                                  str(path),str(p),"--require-plan-sha256",pin],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                self.assertEqual(json.loads(r.stdout),review(path,raw,pin))
            # Identical formula caches, different raw formula declarations.
            def cache(path):
                with ZipFile(path) as z:
                    page=ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
                    return [v.text for v in page.findall(f".//{tag(S,'v')}")]
            self.assertEqual(cache(a),cache(b))
            with ZipFile(b) as src,ZipFile(c,"w") as out:
                for n in src.namelist():
                    payload=src.read(n)
                    if n=="xl/worksheets/sheet1.xml":
                        page=ET.fromstring(payload);page.find(f".//{tag(S,'f')}").set("t","shared");payload=ET.tostring(page)
                    out.writestr(n,payload)
            with self.assertRaises(ValueError):review(c,raw,pin)
            self.assertEqual(before,{x:x.read_bytes() for x in (a,b)})
