"""Audit plain top-level Pandoc paragraphs independently of flattened text."""
import argparse,hashlib,json,re
from pathlib import Path

def canonical(s):
    return re.sub(r'[ \t\r\n]+',' ',s).strip(' ')

def approved(value):
    if type(value) is not list or not 1<=len(value)<=10000 or any(type(s) is not str or not s or len(s)>100000 or canonical(s)!=s for s in value):
        raise ValueError('explicit canonical paragraph list')
    return value

def project(doc):
    if type(doc) is not dict or type(doc.get('blocks')) is not list or len(doc['blocks'])>10000:raise ValueError('bounded Pandoc blocks')
    rows=[]
    for b in doc['blocks']:
        if type(b) is not dict or b.get('t')!='Para' or type(b.get('c')) is not list or len(b['c'])>100000:raise ValueError('plain top-level Para only')
        pieces=[]
        for v in b['c']:
            if type(v) is not dict:raise ValueError('plain inline')
            if v.get('t')=='Str' and type(v.get('c')) is str:pieces.append(v['c'])
            elif v.get('t') in ('Space','SoftBreak'):pieces.append(' ')
            else:raise ValueError('unsupported inline')
        text=canonical(''.join(pieces))
        if not text or len(text)>100000:raise ValueError('bounded nonempty para')
        rows.append(text)
    return rows

def review(plan,doc):
    expected=approved(plan)
    actual=project(doc)
    def offsets(rows):
        pos=0;out=[]
        for r in rows[:-1]:
            pos+=len(r);out.append(pos);pos+=1
        return out
    flat_expected=' '.join(expected);flat_actual=' '.join(actual)
    return dict(expected_paragraphs=len(expected),observed_paragraphs=len(actual),expected_boundaries=offsets(expected),
                observed_boundaries=offsets(actual),text_matches=flat_expected==flat_actual,paragraphs_match=expected==actual,matched=expected==actual)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan',type=Path);p.add_argument('pandoc_json',type=Path);p.add_argument('--plan-sha256',required=True);a=p.parse_args()
    def read(path):
        with path.open('rb') as f:b=f.read(8*1024*1024+1)
        if len(b)>8*1024*1024:raise ValueError('byte cap')
        return b
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate key')
            d[k]=v
        return d
    try:
        raw=read(a.plan)
        if hashlib.sha256(raw).hexdigest()!=a.plan_sha256:raise ValueError('plan pin')
        r=review(json.loads(raw,object_pairs_hook=unique),json.loads(read(a.pandoc_json),object_pairs_hook=unique))
    except (ValueError,TypeError,OSError,RecursionError):p.exit(2,'paragraph evidence unavailable\n')
    print(json.dumps(r,sort_keys=True));return int(not r['matched'])
if __name__=='__main__':raise SystemExit(main())
