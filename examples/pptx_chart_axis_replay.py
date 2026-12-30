import io,json,zipfile,collections,xml.etree.ElementTree as ET,tempfile,hashlib
from pathlib import Path
from lxml import etree
from batchreceipt import pptx_chart_axis_review
from pptx import Presentation
from pptx.chart.data import CategoryChartData,XyChartData,BubbleChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.util import Inches
import pptx
from examples.pptx_chart_axis_receipt import review_xml
C="{http://schemas.openxmlformats.org/drawingml/2006/chart}"
SCHEMA=etree.XMLSchema(etree.fromstring(b'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"><xs:element name="id" type="xs:unsignedInt"/></xs:schema>'))
def unsigned(node):
    leaf=etree.Element('id');leaf.text=node.get('val');return SCHEMA.validate(leaf)
def types():
 for t in XL_CHART_TYPE:
  if t.name.startswith(("XY_","BUBBLE")) or t.name in ("AREA","AREA_STACKED","AREA_STACKED_100","BAR_CLUSTERED","BAR_STACKED","BAR_STACKED_100","COLUMN_CLUSTERED","COLUMN_STACKED","COLUMN_STACKED_100","LINE","LINE_MARKERS","LINE_STACKED","LINE_STACKED_100","LINE_MARKERS_STACKED","LINE_MARKERS_STACKED_100","PIE","PIE_EXPLODED","DOUGHNUT","DOUGHNUT_EXPLODED","RADAR","RADAR_FILLED","RADAR_MARKERS"):yield t
def chart(t):
 p=Presentation();slide=p.slides.add_slide(p.slide_layouts[6])
 if t.name.startswith("XY_"):
  d=XyChartData();s=d.add_series("S");s.add_data_point(1,2);s.add_data_point(2,4)
 elif t.name.startswith("BUBBLE"):
  d=BubbleChartData();s=d.add_series("S");s.add_data_point(1,2,3);s.add_data_point(2,4,5)
 else:
  d=CategoryChartData();d.categories=["A","B"];d.add_series("S",[1,2])
 slide.shapes.add_chart(t,Inches(1),Inches(1),Inches(4),Inches(3),d)
 b=io.BytesIO();p.save(b)
 return b.getvalue()
def axes(root):
 vals=[int(e.attrib['val']) for e in root.iter() if e.tag in (C+'axId',C+'crossAx')]
 declarations=[];references=[]
 for e in root.iter():
  if e.tag in {C+n for n in ('catAx','valAx','dateAx','serAx')}:
   declarations.append(int(e.find(C+'axId').attrib['val']))
   references.append(int(e.find(C+'crossAx').attrib['val']))
  elif e.tag.endswith('Chart'):references.extend(int(x.attrib['val']) for x in e.findall(C+'axId'))
 return vals,declarations,references
rows=[]
for t in types():
 try:raw=chart(t)
 except NotImplementedError:continue
 with zipfile.ZipFile(io.BytesIO(raw)) as z:r=ET.fromstring(z.read("ppt/charts/chart1.xml"))
 vals,decl,refs=axes(r)
 assert set(refs)<=set(decl) and len(decl)==len(set(decl))
 before=review_xml(r)
 old_bad=sum(not 0<=n<=0xffffffff for n in vals)
 assert old_bad==sum(not unsigned(e) for e in r.iter() if e.tag in (C+"axId",C+"crossAx"))
 for e in r.iter():
  if e.tag in (C+'axId',C+'crossAx'):
   v=int(e.attrib['val'])
   if v<0:e.attrib['val']=str(v&0xffffffff)
 after=review_xml(r)
 assert before["invalid_unsigned_ids"]==old_bad
 assert before["matches"]==(bool(vals) and old_bad==0)
 assert after["matches"]==bool(vals)
 new,decl2,refs2=axes(r)
 assert set(refs2)<=set(decl2) and len(decl2)==len(set(decl2))
 assert all(0<=n<=0xffffffff for n in new)
 with tempfile.TemporaryDirectory() as tmp:
  original=Path(tmp)/"original.pptx";original.write_bytes(raw)
  fixed=Path(tmp)/"control.pptx"
  with zipfile.ZipFile(io.BytesIO(raw)) as src,zipfile.ZipFile(fixed,"w") as dst:
   for item in src.infolist():
    dst.writestr(item,ET.tostring(r) if item.filename=="ppt/charts/chart1.xml" else src.read(item))
  for file,expected in ((original,before),(fixed,after)):
   report=pptx_chart_axis_review(file,"ppt/charts/chart1.xml",hashlib.sha256(file.read_bytes()).hexdigest())
   assert report==expected
 assert all(unsigned(e) for e in r.iter() if e.tag in (C+"axId",C+"crossAx"))
 rows.append({"chart":t.name,"nodes":len(vals),"negative":old_bad,"axis_count":len(decl),"graph_same":list(map(lambda x:x&0xffffffff,decl))==decl2 and list(map(lambda x:x&0xffffffff,refs))==refs2})
print(json.dumps({"pptx":pptx.__version__,"rows":rows},sort_keys=True))
