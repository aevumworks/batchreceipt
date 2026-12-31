import hashlib,io,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
from examples.docx_style_binding_receipt import compare,inventory
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
P='http://schemas.openxmlformats.org/package/2006/relationships'
def doc(style='Note',base='Normal',extra='',text='same',normal_extra=''):
    pstyle=f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style is not None else ''
    root=f'<w:document xmlns:w="{W}"><w:body><w:p>{pstyle}<w:r><w:t>{text}</w:t></w:r></w:p><w:sectPr/></w:body></w:document>'
    definitions=f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="Normal" w:default="1">{normal_extra}</w:style><w:style w:type="paragraph" w:styleId="Note"><w:basedOn w:val="{base}"/>{extra}</w:style></w:styles>'
    links=f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/styles" Target="styles.xml"/></Relationships>'
    out=io.BytesIO()
    with ZipFile(out,'w') as z:
        for n,v in [('word/document.xml',root),('word/styles.xml',definitions),('word/_rels/document.xml.rels',links)]:z.writestr(n,v)
    return out.getvalue()
class StyleBindingTests(unittest.TestCase):
    def check(self,a,b):return compare(a,b,hashlib.sha256(a).hexdigest(),[0])
    def test_style_definition_change_independent_of_text_and_binding(self):
        a=doc();b=doc(extra='<w:rPr><w:b/></w:rPr>');r=self.check(a,b)
        self.assertFalse(r['matched']);change=r['changes'][0];self.assertTrue(change['text_matches']);self.assertTrue(change['binding_matches']);self.assertFalse(change['chain_matches'])
        self.assertTrue(self.check(a,a)['matched'])
    def test_missing_and_default_are_explicit_not_rendered_fallback(self):
        a=doc('Missing');b=doc();self.assertEqual(inventory(a,[0])[0]['chain'],[{'id':'Missing','state':'not_materialized'}]);self.assertFalse(self.check(a,b)['matched'])
        base=doc(style=None);self.assertEqual(inventory(base,[0])[0]['default_style'],'Normal');self.assertFalse(self.check(base,doc(style=None,normal_extra='<w:rPr><w:i/></w:rPr>'))['matched'])
        with self.assertRaises(ValueError):inventory(doc(base='Note'),[0])
    def test_cli_pinned_and_read_only(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'approved.docx';b=Path(d)/'actual.docx';a.write_bytes(doc());pin=hashlib.sha256(a.read_bytes()).hexdigest()
            for payload,h,code in ((doc(),pin,0),(doc('Missing'),pin,1),(doc(),'0'*64,2)):
                b.write_bytes(payload);before=(a.read_bytes(),b.read_bytes());p=subprocess.run([sys.executable,'-S','-B','-m','examples.docx_style_binding_receipt',str(a),str(b),'--approved-sha256',h,'--paragraph','0'],capture_output=True);self.assertEqual(p.returncode,code,p.stderr);self.assertEqual(before,(a.read_bytes(),b.read_bytes()))
