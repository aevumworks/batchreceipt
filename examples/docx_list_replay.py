"""Create actual Word files via python-docx and replay selected list declarations."""
import hashlib,io,json
from examples.docx_list_receipt import compare

def make(mode):
    from docx import Document
    d=Document();n=d.part.numbering_part.element
    ids=[n.add_num(0).numId,n.add_num(0).numId]
    if mode=='renumber':ids=[n.add_num(0).numId,n.add_num(0).numId]
    if mode=='wrong-format':ids[1]=n.add_num(4).numId
    if mode=='different-start':
        from docx.oxml.ns import qn
        level=n.xpath('./w:abstractNum[@w:abstractNumId="0"]/w:lvl')[0]
        level.find(qn('w:start')).set(qn('w:val'),'3')
    if mode=='merge':ids[1]=ids[0]
    if mode=='split':ids.append(n.add_num(0).numId)
    for i,t in enumerate(('Inspect receipt','Confirm quantity','Check label','Record delivery')):
        p=d.add_paragraph(t)
        if mode=='text-only':continue
        pr=p._p.get_or_add_pPr().get_or_add_numPr()
        pr.get_or_add_ilvl().val=0
        pr.get_or_add_numId().val=ids[2] if mode=='split' and i==1 else ids[i//2]
    out=io.BytesIO();d.save(out);return out.getvalue()

def run():
    import docx
    a=make('preserve');text=lambda raw:[p.text for p in docx.Document(io.BytesIO(raw)).paragraphs]
    rows=[]
    for mode in ('preserve','renumber','merge','split','wrong-format','different-start','text-only'):
        b=make(mode);r=compare(a,b,hashlib.sha256(a).hexdigest(),[0,1,2,3])
        rows.append({'case':mode,'literal_equal':text(a)==text(b),'matches':r['matches'],'changed':r['changed']})
    return {'python_docx':docx.__version__,'cases':rows}
if __name__=='__main__':print(json.dumps(run(),indent=2,sort_keys=True))
