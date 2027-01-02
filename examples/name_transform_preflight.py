"""Preflight exact local-path identity under an explicitly chosen transform."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

LIMIT=2*1024*1024

def sha(raw):return hashlib.sha256(raw).hexdigest()

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate JSON field')
        out[k]=v
    return out

def path_ok(s):
    return isinstance(s,str) and bool(s) and '\x00' not in s and '\\' not in s and all(p not in ('','.','..') for p in s.split('/'))

def manifest(x):
    if not isinstance(x,list) or len(x)>10000:raise ValueError('bounded file roster')
    out={}
    for r in x:
        if not isinstance(r,dict) or set(r)!={'path','sha256'} or not path_ok(r['path']) or r['path'] in out or not isinstance(r['sha256'],str) or not re.fullmatch('[0-9a-f]{64}',r['sha256']):
            raise ValueError('invalid or duplicate file record')
        r['path'].encode('utf8');out[r['path']]=r['sha256']
    return out

def ancestors(s):
    p=s.split('/')
    return ['/'.join(p[:i]) for i in range(1,len(p))]

def preflight(raw,pin):
    if len(raw)>LIMIT or sha(raw)!=pin:raise ValueError('source roster pin mismatch')
    x=json.loads(raw.decode('utf8'),object_pairs_hook=unique)
    if not isinstance(x,dict) or set(x)!={'transform','files'} or x['transform'] not in ('nfc','nfd','ascii-lowercase'):
        raise ValueError('explicit supported transform required')
    files=manifest(x['files']);dirs={d for p in files for d in ancestors(p)}
    if dirs&files.keys():raise ValueError('source file/directory conflict')
    def transform(s):
        if x['transform']=='ascii-lowercase':
            if not s.isascii():raise ValueError('ASCII-only lowercase contract')
            return s.lower()
        return unicodedata.normalize(x['transform'].upper(),s)
    destinations=defaultdict(list)
    for p in sorted(files.keys()|dirs):
        dest='/'.join(transform(s) for s in p.split('/'))
        if not path_ok(dest):raise ValueError('invalid transformed path')
        destinations[dest].append(p)
    collisions=[dict(target=p,sources=orig) for p,orig in sorted(destinations.items()) if len(orig)>1]
    mapping=[dict(source=p,target='/'.join(transform(s) for s in p.split('/')),sha256=hashval) for p,hashval in sorted(files.items())]
    return dict(accepted=not collisions,files=len(files),collisions=collisions,mapping=mapping)

def review(raw,pin,observed):
    report=preflight(raw,pin)
    if not report['accepted']:return dict(matched=False,reason='non-injective transform',collisions=report['collisions'])
    expected={r['target']:r['sha256'] for r in report['mapping']}
    actual=manifest(json.loads(observed.decode('utf8'),object_pairs_hook=unique))
    missing=sorted(expected.keys()-actual.keys());extra=sorted(actual.keys()-expected.keys());changed=sorted(p for p in expected.keys()&actual.keys() if expected[p]!=actual[p])
    return dict(matched=not(missing or extra or changed),missing=missing,extra=extra,changed=changed)

def bounded(p):
    with Path(p).open('rb') as f:raw=f.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError('input budget')
    return raw

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('plan');p.add_argument('--require-plan-sha256',required=True);p.add_argument('--observed')
    a=p.parse_args()
    try:
        raw=bounded(a.plan)
        result=review(raw,a.require_plan_sha256,bounded(a.observed)) if a.observed else preflight(raw,a.require_plan_sha256)
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        p.exit(2,'path evidence unavailable\n')
    print(json.dumps(result,ensure_ascii=False,sort_keys=True));return int(not result.get('matched',result.get('accepted',False)))
if __name__=='__main__':raise SystemExit(main())
