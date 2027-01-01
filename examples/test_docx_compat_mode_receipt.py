import io,zipfile,unittest
from examples.docx_compat_mode_receipt import review,W,R,P,URI

def fixture(values,linked=True):
 b=io.BytesIO()
 with zipfile.ZipFile(b,"w") as z:
  z.writestr("_rels/.rels",f'<Relationships xmlns="{P}"><Relationship Id="r1" Type="{R}/officeDocument" Target="word/document.xml"/></Relationships>')
  z.writestr("word/document.xml",f'<w:document xmlns:w="{W}"><w:body/></w:document>')
  rel=f'<Relationship Id="r2" Type="{R}/settings" Target="settings.xml"/>' if linked else ""
  z.writestr("word/_rels/document.xml.rels",f'<Relationships xmlns="{P}">{rel}</Relationships>')
  refs="".join(f'<w:compatSetting w:name="compatibilityMode" w:uri="{URI}" w:val="{v}"/>' for v in values)
  z.writestr("word/settings.xml",f'<w:settings xmlns:w="{W}"><w:compat>{refs}</w:compat></w:settings>')
 return b.getvalue()
class CompatTest(unittest.TestCase):
 def test_explicit_declaration(self):
  for values,match in [(["15"],True),(["14"],False),([],False),(["15","15"],False),(["14","15"],False)]:
   result=review(fixture(values),"15");self.assertEqual(result["matched"],match)
  self.assertEqual(review(fixture(["15"],False),"15")["status"],"no_settings_relationship")
  self.assertTrue(review(fixture(["14"]),"14")["matched"])
