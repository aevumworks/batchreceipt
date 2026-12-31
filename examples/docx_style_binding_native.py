"""Actual python-docx generated packages, not Word rendering or invalid files."""
import hashlib,io,json
import docx
from docx.enum.style import WD_STYLE_TYPE
from examples.docx_style_binding_receipt import compare,inventory

def save(d):
    b=io.BytesIO();d.save(b);return b.getvalue()
def build():
    d=docx.Document();s=d.styles.add_style('Fixture Note',WD_STYLE_TYPE.PARAGRAPH);s.base_style=d.styles['Normal'];s.font.bold=False
    d.add_paragraph('same text',style='Fixture Note');d.add_paragraph('same text',style='Heading 1');d.add_paragraph('plain text')
    return d

def run():
    rows=[]
    for kind in ('binding','base','definition','missing_definition','swap','unrelated','implicit_default','latent_materialized'):
        for select in ([0,1,2],[0]):
            a=build();b=build();
            if kind=='binding':b.paragraphs[0].style='Heading 1'
            elif kind=='base':b.styles['Fixture Note'].base_style=b.styles['Heading 1']
            elif kind=='definition':b.styles['Fixture Note'].font.bold=True
            elif kind=='missing_definition':
                node=b.styles['Fixture Note'].element;node.getparent().remove(node)
            elif kind=='swap':b.paragraphs[0].style='Heading 1';b.paragraphs[1].style='Fixture Note'
            elif kind=='unrelated':b.styles['Title'].font.bold=True
            elif kind=='implicit_default':b.styles['Normal'].font.bold=True
            else:
                a.paragraphs[0]._p.style='CommentText';b.paragraphs[0]._p.style='CommentText';b.styles.add_style('CommentText',WD_STYLE_TYPE.PARAGRAPH)
            before,after=save(a),save(b);r=compare(before,after,hashlib.sha256(before).hexdigest(),select)
            assert all(x['text_matches'] for x in r['changes'])
            assert r['matched']==(kind=='unrelated'),(kind,select,r)
            inv=inventory(after,select)
            rows.append({'kind':kind,'selected':select,'report':{'matched':r['matched'],'changes':[{k:v for k,v in x.items() if k not in ('approved_binding','actual_binding')} for x in r['changes']]},'states':{str(i):[v['state'] for v in inv[i]['chain']] for i in select}})
    return {'python_docx':docx.__version__,'cases':len(rows),'disagreements':sum(not r['report']['matched'] for r in rows),'rows_sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
if __name__=='__main__':print(json.dumps(run(),sort_keys=True,indent=2))
