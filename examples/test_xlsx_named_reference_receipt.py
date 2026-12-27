import importlib.util
import unittest

from examples.xlsx_named_reference_receipt import target
from examples.xlsx_named_reference_replay import replay


class SelectedNameTests(unittest.TestCase):
    def test_scope_of_absolute_reference_parser(self):
        sheets=["Data","Sales Data","Bob's Data"]
        self.assertEqual(target("Data!$B$2",sheets),{"sheet":"Data","cells":["B2","B2"]})
        self.assertEqual(target("'Sales Data'!$A$1:$XFD$1048576",sheets),
                         {"sheet":"Sales Data","cells":["A1","XFD1048576"]})
        self.assertEqual(target("'Bob''s Data'!$A$1",sheets)["sheet"],"Bob's Data")
        for value in ("Data!B2","Data!$B$3:$B$2","Data!$XFE$1","Data!$A$1048577",
                      "OFFSET(Data!$B$2,1,0)","Data!$B$2,Data!$B$3","'[external.xlsx]Data'!$B$2",
                      "Data:Other!$B$2","#REF!","Missing!$A$1","Data!$A$0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                target(value,sheets)

    @unittest.skipUnless(all(importlib.util.find_spec(m) for m in ("openpyxl","xlsxwriter")),
                         "optional native XLSX dependencies")
    def test_actual_named_scope_and_identical_sheet_body(self):
        r=replay()
        self.assertTrue(r["source_unchanged"])
        for row in r["cases"].values():
            self.assertTrue(row["same_sheet_xml"])
            self.assertEqual(row["formula"],"=ApprovedTotal")
            self.assertEqual(row["cache"],10)
        a,b,c,d=(r["cases"][k] for k in ("approved","wrong_global","wrong_local","same_target_local"))
        self.assertTrue(a["same_declaration"])
        self.assertFalse(b["same_effective_target"])
        self.assertTrue(b["same_effective_scope"])
        self.assertFalse(c["same_effective_target"])
        self.assertFalse(c["same_effective_scope"])
        self.assertTrue(d["same_effective_target"])
        self.assertFalse(d["same_declaration"])
        self.assertEqual([row["direct_target_value"] for row in (a,b,c,d)],[10,20,20,10])


class WorkbookScopeControls(unittest.TestCase):
    def setUp(self):
        from pathlib import Path
        import tempfile
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.approved=self.make("approved",'<definedName name="ApprovedTotal">Data!$B$2</definedName>')

    def make(self,name,definitions,*,relation="worksheets/sheet2.xml",omit=False):
        from zipfile import ZipFile
        from examples.xlsx_merge_receipt import S,R,P
        path=self.root/(name+".xlsx")
        book=(f'<workbook xmlns="{S}" xmlns:r="{R}"><sheets>'
              '<sheet name="Summary" sheetId="1" r:id="rId1"/>'
              '<sheet name="Data" sheetId="2" r:id="rId2"/>'
              '</sheets><definedNames>'+definitions+'</definedNames></workbook>')
        rels=(f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/>'
              f'<Relationship Id="rId2" Type="{R}/worksheet" Target="{relation}"/></Relationships>')
        with ZipFile(path,"w") as z:
            z.writestr("xl/workbook.xml",book)
            z.writestr("xl/_rels/workbook.xml.rels",rels)
            z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{S}"><sheetData/></worksheet>')
            if not omit:
                z.writestr("xl/worksheets/sheet2.xml",f'<worksheet xmlns="{S}"><sheetData/></worksheet>')
        return path

    def test_declared_scope_precedence_and_unrelated_name_ignored(self):
        from examples.xlsx_named_reference_receipt import compare
        global_name='<definedName name="ApprovedTotal">Data!$B$2</definedName>'
        controls=[
            ("case_quote",'<definedName name="APPROVEDTOTAL">\'Data\'!$B$2:$B$2</definedName>',True,True,True),
            ("other_sheet_local",global_name+'<definedName name="ApprovedTotal" localSheetId="1">OFFSET(Data!$B$2,1,0)</definedName>',True,True,True),
            ("override",global_name+'<definedName name="approvedtotal" localSheetId="0">Data!$B$3</definedName>',False,False,False),
            ("same_target",global_name+'<definedName name="ApprovedTotal" localSheetId="0">Data!$B$2</definedName>',False,True,False),
        ]
        for name,definitions,match,target_match,scope_match in controls:
            with self.subTest(name=name):
                result=compare(self.approved,self.make(name,definitions),"Summary","approvedtotal")
                self.assertEqual((result["matches"],result["same_effective_target"],result["same_effective_scope"]),
                                 (match,target_match,scope_match))

    def test_reject_ambiguous_or_unavailable_selected_bindings(self):
        from examples.xlsx_named_reference_receipt import read
        global_name='<definedName name="ApprovedTotal">Data!$B$2</definedName>'
        bad=[
            ("duplicate",global_name+'<definedName name="APPROVEDTOTAL">Data!$B$3</definedName>'),
            ("duplicate_local",global_name+'<definedName name="ApprovedTotal" localSheetId="0">Data!$B$3</definedName>'*2),
            ("dynamic",'<definedName name="ApprovedTotal">OFFSET(Data!$B$2,1,0)</definedName>'),
            ("invalid_scope",global_name+'<definedName name="ApprovedTotal" localSheetId="2">Data!$B$2</definedName>'),
            ("missing_name",'<definedName name="Other">Data!$B$2</definedName>'),
            ("external",'<definedName name="ApprovedTotal">\'[other.xlsx]Data\'!$B$2</definedName>'),
        ]
        for name,definitions in bad:
            with self.subTest(name=name), self.assertRaises(ValueError):
                read(self.make(name,definitions),"Summary","ApprovedTotal")
        with self.assertRaises(ValueError):
            read(self.make("badrel",global_name,relation="../external.xml"),"Summary","ApprovedTotal")
        with self.assertRaises(KeyError):
            read(self.make("missing_target_sheet",global_name,omit=True),"Summary","ApprovedTotal")

    def test_cli_tristate_and_no_writes(self):
        import json
        import subprocess
        import sys
        mismatch=self.make("changed",'<definedName name="ApprovedTotal">Data!$B$3</definedName>')
        missing=self.make("missing","")
        for p,code in ((self.approved,0),(mismatch,1),(missing,2)):
            with self.subTest(path=p.name):
                originals=[self.approved.read_bytes(),p.read_bytes()]
                r=subprocess.run([sys.executable,"-B","-m","examples.xlsx_named_reference_receipt",
                                  str(self.approved),str(p),"--sheet","Summary","--name","ApprovedTotal"],
                                 capture_output=True,text=True)
                self.assertEqual(r.returncode,code,r.stderr)
                if code!=2:self.assertEqual(json.loads(r.stdout)["matches"],code==0)
                self.assertEqual(originals,[self.approved.read_bytes(),p.read_bytes()])
