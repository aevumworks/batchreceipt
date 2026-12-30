import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from examples.docx_language_span_receipt import W,paragraph,compare

class Projection(unittest.TestCase):
 def test_split_span_equivalence_and_scope(self):
  def parse(s):return paragraph(ET.fromstring(f'<w:p xmlns:w="{W}">{s}</w:p>'))
  a=parse('<w:r><w:rPr><w:lang w:val="en-US"/></w:rPr><w:t>Alpha</w:t></w:r>')
  b=parse('<w:r><w:rPr><w:lang w:val="EN-us"/></w:rPr><w:t>Al</w:t></w:r><w:r><w:rPr><w:lang w:val="en-US"/></w:rPr><w:t>pha</w:t></w:r>')
  self.assertEqual(a,b);self.assertEqual(a,('Alpha',((0,5,'en-us',None,None),)))
  self.assertNotEqual(a,parse('<w:r><w:t>Alpha</w:t></w:r>'))
  with self.assertRaises(ValueError):parse('<w:hyperlink><w:r><w:t>Alpha</w:t></w:r></w:hyperlink>')
  with self.assertRaises(ValueError):parse('<w:r><w:rPr><w:lang w:val="en-US"/><w:lang w:val="fr-FR"/></w:rPr><w:t>Alpha</w:t></w:r>')

@unittest.skipUnless(importlib.util.find_spec('docx'),'native Word fixture writer required')
class NativeLanguage(unittest.TestCase):
 def test_native_spans_and_cli(self):
  from examples.docx_language_span_replay import run,make,FIXTURES
  observed=run();self.assertEqual(observed,json.loads(Path(__file__).with_name('docx-language-spans-observed.json').read_text()));cases=observed['cases'];self.assertEqual(len(cases),10);self.assertEqual(sum(x['matches'] for x in cases),4);self.assertTrue(all(x['literal_equal'] for x in cases))
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);a=p/'a.docx';b=p/'b.docx';raw=make(FIXTURES[0],'preserve');a.write_bytes(raw);pin=hashlib.sha256(raw).hexdigest();args=[sys.executable,'-S','-B','-m','examples.docx_language_span_receipt',str(a),str(b),'--paragraph','0','--require-approved-sha256',pin]
   for mode,code in [('split',0),('rewrite',1),('wrong',1),('remove',1)]:
    b.write_bytes(make(FIXTURES[0],mode));r=subprocess.run(args,capture_output=True);self.assertEqual(r.returncode,code,r.stderr);self.assertEqual(json.loads(r.stdout),compare(a.read_bytes(),b.read_bytes(),pin,[0]));self.assertNotIn('Bonjour',r.stdout.decode())
   self.assertEqual(subprocess.run(args[:-1]+['0'*64],capture_output=True).returncode,2);self.assertEqual(a.read_bytes(),raw)
if __name__=='__main__':unittest.main()
