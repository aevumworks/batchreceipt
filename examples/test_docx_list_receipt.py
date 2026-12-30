import hashlib, importlib.util, io, json, subprocess, sys, tempfile, unittest
from pathlib import Path
from zipfile import ZipFile
from examples.docx_list_receipt import compare,W,R,P

def fixture(groups=(4,4,9,9), duplicate=False, override=False, start=1):
    ps=''.join(f'<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="{n}"/></w:numPr></w:pPr><w:r><w:t>item {i}</w:t></w:r></w:p>' for i,n in enumerate(groups))
    abstract=f'<w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="{start}"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl></w:abstractNum>'
    ids=list(dict.fromkeys(groups))
    if duplicate:ids.append(ids[0])
    override_xml='<w:lvlOverride w:ilvl="0"/>' if override else ''
    nums=''.join(f'<w:num w:numId="{n}"><w:abstractNumId w:val="1"/>{override_xml}</w:num>' for n in ids)
    out=io.BytesIO()
    with ZipFile(out,'w') as z:
        z.writestr('word/document.xml',f'<w:document xmlns:w="{W}"><w:body>{ps}</w:body></w:document>')
        z.writestr('word/numbering.xml',f'<w:numbering xmlns:w="{W}">{abstract}{nums}</w:numbering>')
        z.writestr('word/_rels/document.xml.rels',f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/numbering" Target="numbering.xml"/></Relationships>')
    return out.getvalue()

class ListDeclarations(unittest.TestCase):
    def test_partition_and_unsupported(self):
        a=fixture();pin=hashlib.sha256(a).hexdigest();scope=[0,1,2,3]
        self.assertTrue(compare(a,fixture((42,42,8,8)),pin,scope)['matches'])
        self.assertEqual(compare(a,fixture((4,4,4,4)),pin,scope)['changed'],[{'paragraph_ordinal':2,'fields':['selected_list_group']},{'paragraph_ordinal':3,'fields':['selected_list_group']}])
        self.assertEqual(len(compare(a,fixture(start=5),pin,scope)['changed']),4)
        for b in (fixture(duplicate=True),fixture(override=True)):
            with self.assertRaises(ValueError):compare(a,b,pin,scope)
        with self.assertRaises(ValueError):compare(a,a,'0'*64,scope)

@unittest.skipUnless(importlib.util.find_spec('docx'),'native Word fixture writer required')
class NativeLists(unittest.TestCase):
    def test_native_and_cli(self):
        from examples.docx_list_replay import run,make
        actual=run();self.assertEqual(actual,json.loads(Path(__file__).with_name('docx-list-observed.json').read_text()))
        self.assertTrue(all(c['literal_equal'] for c in actual['cases']))
        self.assertEqual(sum(c['matches'] for c in actual['cases']),2)
        with tempfile.TemporaryDirectory(prefix='列表 review ') as td:
            d=Path(td);a=d/'approved.docx';b=d/'delivered.docx';raw=make('preserve');a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest()
            args=[sys.executable,'-S','-B','-m','examples.docx_list_receipt',str(a),str(b),'--paragraph','0','--paragraph','1','--paragraph','2','--paragraph','3','--require-approved-sha256',pin]
            for mode,rc in [('renumber',0),('merge',1),('text-only',1)]:
                b.write_bytes(make(mode));p=subprocess.run(args,capture_output=True)
                self.assertEqual(p.returncode,rc,p.stderr);self.assertNotIn('Inspect receipt',p.stdout.decode())
            self.assertEqual(subprocess.run(args[:-1]+['0'*64],capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),raw)
if __name__=='__main__':unittest.main()
