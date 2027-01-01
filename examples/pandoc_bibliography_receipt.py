"""Check explicit bibliography label/body separators in ordinary DOCX XML."""
import argparse,hashlib,io,json,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
LIMIT=8*1024*1024


def paragraphs(raw):
    if type(raw) is not bytes or len(raw)>LIMIT:raise ValueError('bounded DOCX required')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        member='word/document.xml';entries=[entry for entry in z.infolist() if entry.filename==member]
        if len(entries)!=1 or entries[0].file_size>LIMIT:raise ValueError('unique bounded document XML required')
        root=ET.fromstring(z.read(entries[0]))
    result=[]
    for p in root.iter(W+'p'):
        style=p.find(W+'pPr/'+W+'pStyle')
        if style is None or style.get(W+'val')!='Bibliography':continue
        result.append(''.join((c.text or '') if c.tag==W+'t' else '\t' for c in p.iter() if c.tag in (W+'t',W+'tab')))
    return result


def expected_text(plan):
    if type(plan) is not list or not 1<=len(plan)<=10000:raise ValueError('bounded label/body roster')
    expected=[];body=[]
    for item in plan:
        if type(item) is not dict or set(item)!={'label','body'} or any(type(v) is not str or not v or '\t' in v or '\n' in v or '\r' in v or len(v)>32768 for v in item.values()):raise ValueError('explicit literal label/body required')
        if item['label']!=item['label'].strip():raise ValueError('label must not contain padding')
        expected.append(item['label']+'\t'+item['body']);body.append(item['label']+' \t'+item['body'])
    return expected,body

def review(raw,plan):
    expected,body=expected_text(plan)
    actual=paragraphs(raw);missing=max(0,len(expected)-len(actual));extra=max(0,len(actual)-len(expected))
    wrong=[i for i,(a,b) in enumerate(zip(actual,expected)) if a!=b];redundant=[i for i,(a,b) in enumerate(zip(actual,body)) if a==b]
    return dict(accepted=actual==expected,expected_entries=len(expected),observed_entries=len(actual),missing=missing,extra=extra,
                different_positions=wrong,redundant_space_positions=redundant)


def bounded(path):
    with Path(path).open('rb') as stream:raw=stream.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('file budget')
    return raw


def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate plan member')
        out[k]=v
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('docx');p.add_argument('--plan-sha256',required=True);a=p.parse_args()
    try:
        raw=bounded(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError('plan pin mismatch')
        result=review(bounded(a.docx),json.loads(raw,object_pairs_hook=unique))
    except (OSError,ValueError,TypeError,zipfile.BadZipFile,ET.ParseError,RecursionError):print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(result,sort_keys=True));return 0 if result['accepted'] else 1

if __name__=='__main__':raise SystemExit(main())
