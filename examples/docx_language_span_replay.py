"""Native python-docx direct language declarations across literal text rewrites."""
import hashlib,io,json
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from examples.docx_language_span_receipt import compare,inventory

FIXTURES=[(('Hello ',{'val':'en-US'}),('Bonjour',{'val':'fr-FR'})),(('中文',{'eastAsia':'zh-CN'}),('العربية',{'bidi':'ar-SA'}),(' end',{'val':'en-US'}))]

def make(fixture,mode):
    d=Document();p=d.add_paragraph()
    for text,attrs in fixture:
        chunks=(text[:1],text[1:]) if mode=='split' else (text,)
        for chunk in chunks:
            if not chunk:continue
            r=p.add_run(chunk);l=OxmlElement('w:lang')
            for k,v in attrs.items():l.set(qn('w:'+k),v)
            r._r.get_or_add_rPr().append(l)
    if mode=='rewrite':p.text=p.text
    if mode=='wrong':
        l=p.runs[0]._r.rPr.find(qn('w:lang'));attr=next(iter(fixture[0][1]));l.set(qn('w:'+attr),'de-DE')
    if mode=='remove':
        r=p.runs[0]._r.rPr;r.remove(r.find(qn('w:lang')))
    b=io.BytesIO();d.save(b);return b.getvalue()

def run():
    cases=[]
    for i,f in enumerate(FIXTURES):
        a=make(f,'preserve');source=Document(io.BytesIO(a)).paragraphs[0].text
        for mode in ('preserve','split','rewrite','wrong','remove'):
            b=make(f,mode);literal=Document(io.BytesIO(b)).paragraphs[0].text
            result=compare(a,b,hashlib.sha256(a).hexdigest(),[0]);expect=mode in ('preserve','split')
            if literal!=source or result['matches']!=expect:raise ValueError('native controls disagree')
            cases.append({'fixture':i,'mode':mode,'literal_equal':literal==source,'matches':result['matches'],'changed':result['changed'],'approved_spans':len(inventory(a,[0])[0][1]),'delivered_spans':len(inventory(b,[0])[0][1])})
    return {'cases':cases}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
