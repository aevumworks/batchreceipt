"""Verify explicit picture description strings in a DOCX or single-slide PPTX."""
import argparse,hashlib,io,json,re,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
WP='{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
P='{http://schemas.openxmlformats.org/presentationml/2006/main}'
LIMIT=32*1024*1024

def descriptions(raw,kind):
    if type(raw) is not bytes or not 0<len(raw)<=LIMIT:raise ValueError('bounded office file required')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist();names=[x.filename for x in entries]
        if len(entries)>4096 or len(set(n.casefold() for n in names))!=len(names) or sum(x.file_size for x in entries)>64*1024*1024:raise ValueError('unsupported package inventory')
        if kind=='docx':
            name='word/document.xml'
        elif kind=='pptx':
            slides=[n for n in names if re.fullmatch(r'ppt/slides/slide[1-9][0-9]*\.xml',n)]
            if len(slides)!=1:raise ValueError('single physical slide required')
            name=slides[0]
        else:raise ValueError('unknown office kind')
        if name not in names or z.getinfo(name).file_size>8*1024*1024:raise ValueError('bounded document XML required')
        root=ET.fromstring(z.read(name))
    result=[]
    if kind=='docx':
        if root.tag!=W+'document':raise ValueError('main document required')
        for drawing in root.iter(W+'drawing'):
            props=list(drawing.iter(WP+'docPr'))
            pics=list(drawing.iter('{http://schemas.openxmlformats.org/drawingml/2006/picture}pic'))
            if not pics:continue
            if len(props)!=1 or len(pics)!=1:raise ValueError('ambiguous main-document picture')
            result.append(props[0].get('descr'))
    else:
        if root.tag!=P+'sld':raise ValueError('slide required')
        for pic in root.iter(P+'pic'):
            props=pic.findall(P+'nvPicPr/'+P+'cNvPr')
            if len(props)!=1:raise ValueError('ambiguous slide picture')
            result.append(props[0].get('descr'))
    return result

def validate_expected(expected):
    if type(expected) is not list or not 1<=len(expected)<=128 or any(type(v) is not str or len(v)>4096 for v in expected):raise ValueError('explicit picture description roster required')
    return expected

def review(raw,kind,expected):
    validate_expected(expected)
    actual=descriptions(raw,kind)
    return {'accepted':actual==expected,'expected_pictures':len(expected),'observed_pictures':len(actual),
            'missing_pictures':max(0,len(expected)-len(actual)),'extra_pictures':max(0,len(actual)-len(expected)),
            'absent_description_positions':[i for i,v in enumerate(actual) if v is None],
            'different_description_positions':[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b]}

def bounded(path,limit):
    with Path(path).open('rb') as f:raw=f.read(limit+1)
    if len(raw)>limit:raise ValueError('file budget')
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['docx','pptx']);p.add_argument('plan');p.add_argument('office');p.add_argument('--plan-sha256',required=True);a=p.parse_args()
    try:
        plan=bounded(a.plan,1024*1024)
        if hashlib.sha256(plan).hexdigest()!=a.plan_sha256:raise ValueError('plan digest')
        r=review(bounded(a.office,LIMIT),a.kind,json.loads(plan))
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,zipfile.BadZipFile,ET.ParseError,RecursionError):print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(r,sort_keys=True));return int(not r['accepted'])
if __name__=='__main__':raise SystemExit(main())
