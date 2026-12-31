"""Compare selected direct paragraph style declarations and explicit base-style chains."""
import argparse,hashlib,io,json,re,xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile,BadZipFile
from examples.pptx_slide_sequence_receipt import read,part,MAX_BYTES,MAX_EXPANDED
from examples.docx_hyperlink_receipt import W,R,P
from examples.docx_language_span_receipt import paragraph

def q(n):return f'{{{W}}}{n}'
def one(node,name,optional=False):
    found=node.findall(q(name))
    if len(found)==1:return found[0]
    if not found and optional:return None
    raise ValueError('missing or ambiguous '+name)
def identity(v):
    if type(v) is not str or not 1<=len(v)<=256:raise ValueError('style ID required')
    return v

def inventory(raw,ordinals):
    if not 0<len(raw)<=MAX_BYTES or type(ordinals) is not list or not 1<=len(ordinals)<=128 or any(type(i) is not int or not 0<=i<10000 for i in ordinals) or len(set(ordinals))!=len(ordinals):raise ValueError('bounded selected paragraph ordinals required')
    with ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist();names=[i.filename for i in infos]
        if len(names)>10000 or len({n.casefold() for n in names})!=len(names) or sum(i.file_size for i in infos)>MAX_EXPANDED:raise ValueError('package inventory')
        doc,_=part(z,'word/document.xml');body=one(doc,'body');ps=body.findall(q('p'))
        if doc.tag!=q('document') or any(i>=len(ps) for i in ordinals):raise ValueError('selected direct paragraph unavailable')
        rel,_=part(z,'word/_rels/document.xml.rels');ids=[x.get('Id') for x in rel]
        if rel.tag!=f'{{{P}}}Relationships' or any(x.tag!=f'{{{P}}}Relationship' or not x.get('Id') for x in rel) or len(set(ids))!=len(ids):raise ValueError('ambiguous relationship')
        links=[x for x in rel if x.get('Type')==R+'/styles']
        if len(links)!=1 or links[0].get('Target') not in ('styles.xml','/word/styles.xml') or links[0].get('TargetMode','Internal')!='Internal':raise ValueError('ordinary styles relationship required')
        root,_=part(z,'word/styles.xml');styles={};defaults=[]
        if root.tag!=q('styles'):raise ValueError('styles part required')
        for node in root.findall(q('style')):
            sid=identity(node.get(q('styleId')));kind=node.get(q('type'))
            if sid in styles or not kind:raise ValueError('ambiguous style identity')
            styles[sid]=node
            if kind=='paragraph' and node.get(q('default')) in ('1','true','on'):defaults.append(sid)
        if len(defaults)>1 or len(styles)>10000:raise ValueError('ambiguous default or style budget')
        def chain(sid):
            seen=set();out=[]
            while sid is not None:
                if sid in seen or len(seen)>=64:raise ValueError('style chain cycle or budget')
                seen.add(sid);node=styles.get(sid)
                if node is None:out.append({'id':sid,'state':'not_materialized'});break
                kind=node.get(q('type'))
                if kind!='paragraph':out.append({'id':sid,'state':'wrong_type','type':kind});break
                base=one(node,'basedOn',True)
                # Canonicalize the selected declaration, not unrelated styles.
                raw=ET.canonicalize(ET.tostring(node,encoding='unicode'),rewrite_prefixes=True).encode()
                out.append({'id':sid,'state':'defined','definition_sha256':hashlib.sha256(raw).hexdigest()})
                sid=identity(base.get(q('val'))) if base is not None else None
            return out
        result={}
        for i in ordinals:
            node=ps[i];text,_=paragraph(node);props=one(node,'pPr',True);pstyle=one(props,'pStyle',True) if props is not None else None
            explicit=identity(pstyle.get(q('val'))) if pstyle is not None else None
            start=explicit if explicit is not None else defaults[0] if defaults else None
            result[i]={'text_sha256':hashlib.sha256(text.encode()).hexdigest(),'explicit_style':explicit,'default_style':defaults[0] if explicit is None and defaults else None,'chain':chain(start)}
        return result

def compare(approved,delivered,pin,ordinals):
    if hashlib.sha256(approved).hexdigest()!=pin:raise ValueError('approved snapshot pin')
    a,b=inventory(approved,ordinals),inventory(delivered,ordinals)
    changed=[{'ordinal':i,'text_matches':a[i]['text_sha256']==b[i]['text_sha256'],'binding_matches':a[i]['explicit_style']==b[i]['explicit_style'] and a[i]['default_style']==b[i]['default_style'],'chain_matches':a[i]['chain']==b[i]['chain'],
              'approved_binding':{k:v for k,v in a[i].items() if k!='text_sha256'},
              'actual_binding':{k:v for k,v in b[i].items() if k!='text_sha256'}} for i in ordinals if a[i]!=b[i]]
    return {'matched':not changed,'changes':changed}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('approved',type=Path);p.add_argument('delivered',type=Path);p.add_argument('--approved-sha256',required=True);p.add_argument('--paragraph',action='append',type=int,required=True);a=p.parse_args()
    try:r=compare(read(a.approved),read(a.delivered),a.approved_sha256,a.paragraph)
    except (OSError,ValueError,KeyError,TypeError,ET.ParseError,BadZipFile):p.exit(2,'paragraph style evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
