import io,json,zipfile,xml.etree.ElementTree as ET
import docx
from examples.docx_compat_mode_receipt import review
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml.ns import qn
W="http://schemas.openxmlformats.org/wordprocessingml/2006/main";URI="http://schemas.microsoft.com/office/word"
def save(d):
 b=io.BytesIO();d.save(b);return b.getvalue()
def read(raw):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  if "word/settings.xml" not in z.namelist():return []
  root=ET.fromstring(z.read("word/settings.xml"))
  return [x.get(qn("w:val")) for x in root.findall(f"{{{W}}}compat/{{{W}}}compatSetting") if x.get(qn("w:name"))=="compatibilityMode" and x.get(qn("w:uri"))==URI]
def set_mode(d,value):
 for x in d.settings.element.xpath(".//w:compatSetting"):
  if x.get(qn("w:name"))=="compatibilityMode" and x.get(qn("w:uri"))==URI:x.set(qn("w:val"),value)
rows=[]
for mode in ("default","explicit14","explicit15","no-settings","fallback-touched"):
 d=docx.Document();d.add_paragraph("Invented report")
 if mode in ("explicit14","explicit15"):set_mode(d,mode[-2:])
 if mode in ("no-settings","fallback-touched"):
  for rid,rel in list(d.part.rels.items()):
   if rel.reltype==RT.SETTINGS:d.part.drop_rel(rid)
  if mode=="fallback-touched":_ = d.settings
 raw=save(d)
 a=read(raw)
 reloaded=docx.Document(io.BytesIO(raw));reloaded.add_paragraph("Later detail")
 resaved=save(reloaded);b=read(resaved)
 assert review(raw,"15")["matched"]==(a==["15"])
 assert review(resaved,"15")["matched"]==(b==["15"])
 rows.append({"case":mode,"first":a,"resaved":b})
print(json.dumps({"docx":docx.__version__,"cases":rows},sort_keys=True,indent=2))
