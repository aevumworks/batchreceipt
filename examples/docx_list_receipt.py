"""Compare explicit single-level Word list bindings and selected-list grouping."""
import argparse, hashlib, io, json, re
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile, BadZipFile

from examples.pptx_slide_sequence_receipt import read, part, MAX_BYTES, MAX_EXPANDED
from examples.docx_hyperlink_receipt import W, R, P
from examples.docx_language_span_receipt import paragraph

def q(name):
    return f'{{{W}}}{name}'

def one(node, name, optional=False):
    found=node.findall(q(name))
    if len(found)==1:return found[0]
    if not found and optional:return None
    raise ValueError('missing or ambiguous numbering declaration')

def value(node, name):
    v=one(node,name).get(q('val'))
    if v is None or len(v)>256:raise ValueError('missing numbering value')
    return v

def natural(v):
    if not isinstance(v,str) or not re.fullmatch(r'0|[1-9][0-9]{0,8}',v):raise ValueError('unsupported numbering integer')
    return int(v)

def indexed(root,name,key):
    result={}
    for item in root.findall(q(name)):
        n=natural(item.get(q(key)))
        if n in result:raise ValueError('ambiguous numbering ID')
        result[n]=item
    return result

def inventory(raw, ordinals):
    if not 0<len(raw)<=MAX_BYTES or not isinstance(ordinals,list) or not 1<=len(ordinals)<=128 or any(type(i) is not int or not 0<=i<10000 for i in ordinals) or len(set(ordinals))!=len(ordinals):raise ValueError('unsupported scope')
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:raise ValueError('package inventory')
        doc,_=part(z,'word/document.xml')
        body=one(doc,'body')
        ps=body.findall(q('p'))
        if doc.tag!=q('document') or any(i>=len(ps) for i in ordinals):raise ValueError('selected body paragraph unavailable')
        # Resolve only the conventional internal numbering relationship.
        rel,_=part(z,'word/_rels/document.xml.rels')
        ids=[x.get('Id') for x in rel]
        if any(x.tag!=f'{{{P}}}Relationship' or not x.get('Id') for x in rel) or len(set(ids))!=len(ids):raise ValueError('ambiguous relationships')
        links=[x for x in rel if x.get('Type')==R+'/numbering']
        if rel.tag!=f'{{{P}}}Relationships' or len(links)!=1 or links[0].tag!=f'{{{P}}}Relationship' or links[0].get('Target') not in ('numbering.xml','/word/numbering.xml') or links[0].get('TargetMode','Internal')!='Internal':raise ValueError('unsupported numbering relationship')
        numbering,_=part(z,'word/numbering.xml')
        if numbering.tag!=q('numbering'):raise ValueError('numbering part unavailable')
        nums=indexed(numbering,'num','numId');abstracts=indexed(numbering,'abstractNum','abstractNumId')
        result={};groups={}
        for i in ordinals:
            p=ps[i];text,_=paragraph(p)
            props=one(p,'pPr',True);pr=one(props,'numPr',True) if props is not None else None
            if pr is None:
                result[i]=(text,None,None)
                continue
            if set(x.tag for x in pr)!={q('ilvl'),q('numId')} or natural(value(pr,'ilvl'))!=0:raise ValueError('explicit single-level numbering required')
            num_id=natural(value(pr,'numId'))
            if num_id==0:
                result[i]=(text,None,None)
                continue
            num=nums[num_id]
            if any(x.tag!=q('abstractNumId') for x in num):raise ValueError('numbering overrides unsupported')
            definition=abstracts[natural(value(num,'abstractNumId'))]
            levels=definition.findall(q('lvl'))
            if len(levels)!=1 or natural(levels[0].get(q('ilvl')))!=0 or any(one(definition,n,True) is not None for n in ('numStyleLink','styleLink')):raise ValueError('single explicit level required')
            lvl=levels[0]
            if any(one(lvl,n,True) is not None for n in ('lvlPicBulletId','lvlRestart','isLgl')):raise ValueError('unsupported level semantics')
            fmt=value(lvl,'numFmt');start=natural(value(lvl,'start'));label=value(lvl,'lvlText')
            if fmt not in ('decimal','lowerLetter','upperLetter','lowerRoman','upperRoman','bullet'):raise ValueError('unsupported numbering format')
            groups.setdefault(num_id,i)
            result[i]=(text,groups[num_id],(fmt,start,label))
        return result

def compare(approved,delivered,pin,ordinals):
    if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{64}',pin) or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError('approved digest mismatch')
    a,b=inventory(approved,ordinals),inventory(delivered,ordinals)
    if not any(row[1] is not None for row in a.values()):raise ValueError('no approved explicit list evidence')
    changes=[]
    for i in ordinals:
        fields=[name for name,x,y in zip(('literal_text','selected_list_group','explicit_level_definition'),a[i],b[i]) if x!=y]
        if fields:changes.append({'paragraph_ordinal':i,'fields':fields})
    return {'matches':not changes,'selected_paragraphs':len(ordinals),'changed':changes,'approved_sha256':pin,'delivered_sha256':hashlib.sha256(delivered).hexdigest(),'scope':'selected_direct_body_paragraphs_and_explicit_single_level_list_declarations','rendered_labels_checked':False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('--paragraph',type=int,action='append',required=True);p.add_argument('--require-approved-sha256',required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.require_approved_sha256,a.paragraph)
    except (OSError,ValueError,TypeError,KeyError,ET.ParseError,BadZipFile,RuntimeError,RecursionError):p.exit(2,'DOCX list declaration evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matches'])

if __name__=='__main__':raise SystemExit(main())
