"""Real writer plus broad raw-declaration controls for the composable receipt."""
from hashlib import sha256
import importlib.util
import json
from examples.xlsx_batch_review import observe
from pathlib import Path
import re
import tempfile
import unittest
from zipfile import ZipFile, ZIP_DEFLATED
from examples.xlsx_declaration_receipt import compare

@unittest.skipUnless(importlib.util.find_spec("xlsxwriter"),"optional native writer")
class ConditionalRules(unittest.TestCase):
    def test_actual_workbook_controls(self):
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);approved=root/"approved.xlsx"
            with xlsxwriter.Workbook(approved) as book:
                sheet=book.add_worksheet("Report")
                sheet.write_column("B2",[-1,6,10])
                for n,fmt in ((5,book.add_format({"bg_color":"#FFB000"})),(7,book.add_format({"font_color":"#C00000"}))):
                    sheet.conditional_format("B2:B4",{"type":"cell","criteria":">","value":n,"format":fmt})
            pin=sha256(approved.read_bytes()).hexdigest()
            with ZipFile(approved) as z:parts={name:z.read(name) for name in z.namelist()}
            path="xl/worksheets/sheet1.xml";raw=parts[path];styles="xl/styles.xml"
            block=re.search(rb"<conditionalFormatting .*?</conditionalFormatting>",raw).group()
            first,second=re.findall(rb"<cfRule .*?</cfRule>",block)
            dxfs=re.findall(rb"<dxf>.*?</dxf>",parts[styles]);self.assertEqual(len(dxfs),2)
            stop=first.replace(b'priority="1"',b'priority="1" stopIfTrue="1"')
            switched=block.replace(first+second,first.replace(b'dxfId="0"',b'dxfId="1"')+second.replace(b'dxfId="1"',b'dxfId="0"'))
            candidates=[
                ("same",block,parts[styles],0),
                ("physical order",block.replace(first+second,second+first),parts[styles],0),
                ("DXF reindexed",switched,parts[styles].replace(dxfs[0]+dxfs[1],dxfs[1]+dxfs[0]),0),
                ("stop",block.replace(first,stop),parts[styles],1),
                ("priority",block.replace(first+second,stop.replace(b'priority="1"',b'priority="2"')+second.replace(b'priority="2"',b'priority="1"')),parts[styles],1),
                ("missing",b"",parts[styles],1),
                ("color",block,parts[styles].replace(b"FFC00000",b"FF0000C0"),1),
                ("threshold",block.replace(b"<formula>5</formula>",b"<formula>6</formula>"),parts[styles],1),
                ("formula",block.replace(b"<formula>5</formula>",b"<formula>A1</formula>"),parts[styles],2),
                ("duplicate priority",block.replace(b'priority="2"',b'priority="1"'),parts[styles],2),
                ("missing DXF",block.replace(b'dxfId="1"',b'dxfId="99"'),parts[styles],2),
                ("extension",block+b'<extLst/>',parts[styles],2),
            ]
            for idx,(label,rule,style,expected) in enumerate(candidates):
                with self.subTest(label=label):
                    delivered=root/f"{idx}.xlsx"
                    with ZipFile(delivered,"w",ZIP_DEFLATED) as z:
                        for name,data in parts.items():z.writestr(name,raw.replace(block,rule) if name==path else style if name==styles else data)
                    result,code=compare(approved,delivered,"Report",["conditional-rule"],approved_sha256=pin)
                    self.assertEqual(code,expected)
                    self.assertEqual(result["review"],{0:"match",1:"different",2:"unavailable"}[expected])
            if importlib.util.find_spec("openpyxl"):
                plan={"schema":"batchreceipt.xlsx-batch-review.v1","template_sha256":pin,"sheet":"Report","policy_cells":[],"checks":["conditional-rule"],"jobs":[{"id":str(i),"file":f"{i}.xlsx","cells":[{"kind":"literal","sheet":"Report","cell":"B4","value":10}]} for i in range(len(candidates))]}
                f=root/"plan.json";f.write_text(json.dumps(plan))
                result,code=observe(approved,root,f,sha256(f.read_bytes()).hexdigest())
                self.assertEqual(code,2)
                self.assertEqual([r["checks"]["conditional-rule"] for r in result["jobs"]],[{0:"match",1:"different",2:"unavailable"}[c[3]] for c in candidates])
                self.assertTrue(all(r["checks"]["cells"]=="match" for r in result["jobs"]))
            with self.assertRaises(ValueError):compare(approved,approved,"Report",["conditional-rule"])
            with self.assertRaises(ValueError):compare(approved,approved,"Report",["conditional-rule"],approved_sha256="0"*64)

    def test_native_literal_interval_arity_and_order(self):
        import xlsxwriter
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);approved=root/"approved.xlsx"
            with xlsxwriter.Workbook(approved) as book:
                sheet=book.add_worksheet("Report");sheet.write_column("B2",[5,10,20])
                fmt=book.add_format({"bg_color":"#FFB000","font_color":"#C00000"})
                for op in ("between","not between"):
                    sheet.conditional_format("B2:B4",{"type":"cell","criteria":op,"minimum":5,"maximum":15,"format":fmt})
            pin=sha256(approved.read_bytes()).hexdigest()
            with ZipFile(approved) as z:parts={name:z.read(name) for name in z.namelist()}
            path="xl/worksheets/sheet1.xml";raw=parts[path]
            pair=b"<formula>5</formula><formula>15</formula>"
            self.assertEqual(raw.count(pair),2)
            for i,(label,replacement,expected) in enumerate([
                ("same",pair,0),
                ("upper",b"<formula>5</formula><formula>16</formula>",1),
                ("ordered",b"<formula>15</formula><formula>5</formula>",1),
                ("missing",b"<formula>5</formula>",2),
                ("formula",b"<formula>5</formula><formula>A1</formula>",2),
                ("extra",pair+b"<formula>20</formula>",2),
            ]):
                with self.subTest(label=label):
                    out=root/f"{i}.xlsx"
                    with ZipFile(out,"w",ZIP_DEFLATED) as z:
                        for name,data in parts.items():z.writestr(name,raw.replace(pair,replacement,1) if name==path else data)
                    result,code=compare(approved,out,"Report",["conditional-rule"],approved_sha256=pin)
                    self.assertEqual(code,expected)
                    if expected==0:self.assertEqual(result["checks"]["conditional-rule"]["detail"]["approved"][0]["literal_thresholds"],["5","15"])
