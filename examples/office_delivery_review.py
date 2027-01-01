"""Check an explicit pinned batch of DOCX/PPTX picture and bibliography contracts."""
import argparse,hashlib,json,re
from pathlib import Path
from batchreceipt import output_parts,portable_name_key,valid_sha256,unique_object,bad_constant
from examples.docx_batch_review_core import ordinary,settled_read,UNAVAILABLE,MAX_PLAN,MAX_TOTAL
from examples import office_picture_alt_receipt as pictures
from examples import pandoc_bibliography_receipt as bibliography

SCHEMA='batchreceipt.office-delivery.v1'

def validate(plan):
    if type(plan) is not dict or set(plan)!={'schema','jobs'} or plan['schema']!=SCHEMA:raise ValueError('invalid plan')
    jobs=plan['jobs']
    if type(jobs) is not list or not 1<=len(jobs)<=128:raise ValueError('bounded roster required')
    ids=set();names=set()
    for j in jobs:
        if type(j) is not dict or set(j)!={'id','file','checks'}:raise ValueError('invalid job')
        ident,name,checks=j['id'],j['file'],j['checks']
        if type(ident) is not str or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}',ident) or ident in ids:raise ValueError('invalid id')
        ids.add(ident)
        if type(name) is not str or len(name)>200 or len(output_parts(name))!=1 or Path(name).suffix not in ('.docx','.pptx'):raise ValueError('one portable office filename required')
        key=portable_name_key(name)
        if key in names:raise ValueError('duplicate output')
        names.add(key)
        if type(checks) is not dict or not checks or not set(checks)<={'pictures','bibliography'}:raise ValueError('unknown check')
        if 'pictures' in checks:pictures.validate_expected(checks['pictures'])
        if 'bibliography' in checks:
            if not name.endswith('.docx'):raise ValueError('bibliography requires DOCX')
            bibliography.expected_text(checks['bibliography'])
    return jobs

def observe(stage,plan_path,pin):
    ordinary(stage,True)
    raw=settled_read(plan_path,MAX_PLAN)
    if not valid_sha256(pin) or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError('approved plan digest mismatch')
    jobs=validate(json.loads(raw.decode('utf-8'),object_pairs_hook=unique_object,parse_constant=bad_constant))
    remaining=MAX_TOTAL;results=[]
    for j in jobs:
        row={'id':j['id'],'file':j['file'],'status':'unavailable'}
        limit=min(remaining,pictures.LIMIT,bibliography.LIMIT if 'bibliography' in j['checks'] else pictures.LIMIT)
        try:raw=settled_read(stage/j['file'],limit);remaining-=len(raw)
        except FileNotFoundError:row['status']='missing'
        except UNAVAILABLE:pass
        else:
            if not raw:row['status']='empty'
            else:
                checks=[]
                for key,expected in j['checks'].items():
                    try:
                        report=pictures.review(raw,Path(j['file']).suffix[1:],expected) if key=='pictures' else bibliography.review(raw,expected)
                    except UNAVAILABLE:checks.append({'check':key,'status':'unavailable'})
                    else:checks.append({'check':key,'status':'match' if report['accepted'] else 'different','receipt':report})
                statuses={c['status'] for c in checks}
                row.update(status='unavailable' if 'unavailable' in statuses else 'match' if statuses=={'match'} else 'different',checks=checks,sha256=hashlib.sha256(raw).hexdigest())
        results.append(row)
    statuses={r['status'] for r in results}
    code=2 if 'unavailable' in statuses else int(statuses!={'match'})
    return {'schema':SCHEMA,'plan_sha256':pin,'accepted':None if code==2 else code==0,'producer_executed':False,'jobs':results},code

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--stage',type=Path,required=True);p.add_argument('--plan',type=Path,required=True);p.add_argument('--plan-sha256',required=True);a=p.parse_args()
    try:r,code=observe(a.stage,a.plan,a.plan_sha256)
    except UNAVAILABLE:print(json.dumps({'status':'unavailable'}));return 2
    print(json.dumps(r,ensure_ascii=False,sort_keys=True));return code
if __name__=='__main__':raise SystemExit(main())
