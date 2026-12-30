"""Compare literal main-body paragraph text and explicit Word run-language spans."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile
from examples.pptx_slide_sequence_receipt import read, part, MAX_BYTES, MAX_EXPANDED
from examples.docx_hyperlink_receipt import W


def q(n):return f'{{{W}}}{n}'
FIELDS=('val','eastAsia','bidi')


def language(run):
    props=run.findall(q('rPr'))
    if len(props)>1:raise ValueError('ambiguous run properties')
    nodes=props[0].findall(q('lang')) if props else []
    if len(nodes)>1:raise ValueError('ambiguous run language')
    if not nodes:return (None,None,None)
    node=nodes[0]
    if list(node) or set(node.attrib)-{q(n) for n in FIELDS}:raise ValueError('unsupported language declaration')
    result=[]
    for key in FIELDS:
        value=node.get(q(key))
        if value is not None and not re.fullmatch(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,7}',value):raise ValueError('unsupported language spelling')
        result.append(value.lower() if value is not None else None)
    return tuple(result)


def paragraph(node):
    if node.tag!=q('p'):raise ValueError('direct paragraph required')
    pieces=[];spans=[];at=0
    for index,run in enumerate(node):
        if index==0 and run.tag==q('pPr'):continue
        if run.tag!=q('r'):raise ValueError('literal direct runs only')
        lang=language(run);text=[]
        for j,t in enumerate(run):
            if j==0 and t.tag==q('rPr'):continue
            if t.tag!=q('t') or list(t):raise ValueError('unsupported run content')
            text.append(t.text or '')
        value=''.join(text);end=at+len(value)
        if end>100000:raise ValueError('paragraph text budget')
        if value and any(lang):
            if spans and spans[-1][1]==at and spans[-1][2:]==lang:spans[-1]=(spans[-1][0],end,*lang)
            else:spans.append((at,end,*lang))
        pieces.append(value);at=end
    return ''.join(pieces),tuple(spans)


def inventory(raw,paragraphs):
    if not 0<len(raw)<=MAX_BYTES:raise ValueError('package byte budget')
    if not isinstance(paragraphs,list) or not 1<=len(paragraphs)<=128 or any(type(i) is not int or not 0<=i<10000 for i in paragraphs) or len(set(paragraphs))!=len(paragraphs):raise ValueError('explicit paragraph ordinals required')
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:raise ValueError('package inventory')
        doc,_=part(z,'word/document.xml')
        if doc.tag!=q('document'):raise ValueError('ordinary main document required')
        bodies=doc.findall(q('body'))
        if len(bodies)!=1:raise ValueError('main body unavailable')
        allp=bodies[0].findall(q('p'))
        if any(i>=len(allp) for i in paragraphs):raise ValueError('selected body paragraph unavailable')
        return {i:paragraph(allp[i]) for i in paragraphs}


def compare(approved,delivered,pin,paragraphs):
    if not isinstance(pin,str) or not re.fullmatch(r'[0-9a-f]{64}',pin) or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError('approved digest mismatch')
    a,b=inventory(approved,paragraphs),inventory(delivered,paragraphs)
    if not any(x[1] for x in a.values()):raise ValueError('approved explicit language evidence unavailable')
    changes=[]
    for i in paragraphs:
        fields=[k for k,x,y in zip(('literal_text','explicit_language_spans'),a[i],b[i]) if x!=y]
        if fields:changes.append({'paragraph_ordinal':i,'fields':fields})
    return {'matches':not changes,'selected_paragraphs':len(paragraphs),'changed':changes,'approved_sha256':pin,'delivered_sha256':hashlib.sha256(delivered).hexdigest(),
            'scope':'literal_direct_body_text_and_explicit_run_language_spans','effective_language_checked':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('--paragraph',type=int,action='append',required=True);p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256,a.paragraph)
    except (OSError,ValueError,TypeError,KeyError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):p.exit(2,'DOCX language evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])
if __name__=='__main__':raise SystemExit(main())
