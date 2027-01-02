import io,json
from pypdf import PdfReader,PdfWriter,__version__
from pypdf.generic import NameObject,DictionaryObject,DecodedStreamObject
def sample(size,gap,transform):
 w=PdfWriter(); p=w.add_blank_page(width=300,height=300)
 p[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})})})
 if transform:
  stream=f"q 1 0 0 1 40 200 cm BT /F1 {size} Tf 1 0 0 1 0 0 Tm (HEADING) Tj ET Q q 1 0 0 1 40 {200-gap} cm BT /F1 10 Tf 1 0 0 1 0 0 Tm (body text) Tj ET Q"
 else:
  stream=f"BT /F1 {size} Tf 1 0 0 1 40 200 Tm (HEADING) Tj /F1 10 Tf 1 0 0 1 40 {200-gap} Tm (body text) Tj ET"
 c=DecodedStreamObject(); c.set_data(stream.encode());p[NameObject('/Contents')]=w._add_object(c)
 b=io.BytesIO();w.write(b);b.seek(0);return PdfReader(b).pages[0]
rows=[]
for size in (12,18,24,30):
 for gap in (8,12,16,24):
  for transform in (False,True):
   p=sample(size,gap,transform)
   rows.append(dict(size=size,gap=gap,transform=transform,plain=p.extract_text(),layout=p.extract_text(extraction_mode="layout"),layout_compact=p.extract_text(extraction_mode="layout",layout_mode_space_vertically=False)))
print(json.dumps(dict(version=__version__,rows=rows),sort_keys=True,indent=2))
