"""Native synthetic ruled PDF-to-DOCX table widths."""
import contextlib,io,json,logging,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile
from reportlab.pdfgen import canvas
from pdf2docx import Converter
import docx, importlib.metadata
from docx.shared import Twips
from examples.docx_table_width_receipt import review
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
TEMP=tempfile.TemporaryDirectory()
ROOT=Path(TEMP.name)
logging.getLogger().setLevel(logging.ERROR)
def make(path,widths,x0):
 c=canvas.Canvas(str(path),pagesize=(600,600),invariant=True)
 y0=150; rowh=60
 c.setLineWidth(.8)
 cuts=[x0]
 for w in widths:cuts.append(cuts[-1]+w)
 for x in cuts:c.line(x,y0,x,y0+2*rowh)
 for i in range(3):c.line(cuts[0],y0+i*rowh,cuts[-1],y0+i*rowh)
 c.setFont("Helvetica",12)
 for r in range(2):
  for col in range(3):
   c.drawCentredString((cuts[col]+cuts[col+1])/2,y0+(1-r)*rowh+25,f"R{r+1}C{col+1}")
 c.save()
def inspect(path,expected):
 with ZipFile(path) as z:root=ET.fromstring(z.read("word/document.xml"))
 body=root.find(W+"body")
 margin=body.find(W+"sectPr").find(W+"pgMar")
 pg=body.find(W+"sectPr").find(W+"pgSz")
 tables=body.findall(W+"tbl")
 basic={"tables":len(tables),"page_width":int(pg.get(W+"w")),"margins":[int(margin.get(W+"left")),int(margin.get(W+"right"))]}
 if len(tables)!=1:return dict(basic,available=False)
 t=tables[0]
 grid=[int(x.get(W+"w")) for x in t.find(W+"tblGrid").findall(W+"gridCol")]
 cells=[];labels=[]
 for row in t.findall(W+"tr"):
  cells.append([int(c.find(W+"tcPr").find(W+"tcW").get(W+"w")) for c in row.findall(W+"tc")])
  labels.append(["".join(x.text or "" for x in c.iter(W+"t")) for c in row.findall(W+"tc")])
 avail=labels==[["R1C1","R1C2","R1C3"],["R2C1","R2C2","R2C3"]]
 return dict(basic,available=avail,grid=grid,cells=cells,labels=labels,
             grid_exact=avail and grid==expected,cells_exact=avail and all(c==expected for c in cells),
             grid_cells_agree=avail and all(c==grid for c in cells))
def main():
 out={}
 for x0,total in ((0,600),(20,560),(60,360)):
  for label,frac in (("equal",[1/3]*3),("unequal",[.16,.34,.5]),("reverse",[.5,.34,.16])):
   widths=[round(total*f,6) for f in frac]
   expected=[round(w*20) for w in widths]
   key=f"{x0}:{total}:{label}"
   pdf=ROOT/f"{key.replace(':','-')}.pdf";output=ROOT/f"{key.replace(':','-')}.docx"
   make(pdf,widths,x0)
   try:
    with contextlib.redirect_stdout(io.StringIO()):
     cv=Converter(str(pdf))
     try:cv.convert(str(output),start=0,end=1,multi_processing=False)
     finally:cv.close()
    out[key]={"expected_widths":expected,**inspect(output,expected)}
    assert out[key]["available"], (key,out[key])
    plan={"column_widths_twips":expected,"column_tolerance_twips":4}
    actual=review(output.read_bytes(),plan)
    out[key]["actual_acceptance"]={k:actual[k] for k in ("matched","grid_columns_matched","cell_columns_matched")}
    def control(widths):
     d=docx.Document(output)
     t=d.tables[0]
     for i,w in enumerate(widths):
      t.columns[i].width=Twips(w)
      for row in t.rows:row.cells[i].width=Twips(w)
     raw=io.BytesIO();d.save(raw)
     return review(raw.getvalue(),plan)
    synced=control(expected)
    wrong=control([round(sum(expected)/3)]*3)
    out[key]["synchronized_approved"]=synced["matched"]
    out[key]["equal_width_control"]=wrong["matched"]
    assert synced["matched"]
    assert wrong["matched"]==(max(expected)-min(expected)<=4)
   except Exception as e:out[key]={"expected_widths":expected,"available":False,"error":type(e).__name__}
 print(json.dumps({"pdf2docx":importlib.metadata.version("pdf2docx"),"python_docx":docx.__version__,"cases":out},indent=2,sort_keys=True))
if __name__=="__main__":main()
