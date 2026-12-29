"""Reader-only second-delivery trial: formula/cache agreement is not name-binding agreement."""
import json, shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.try_xlsx_batch import invoke,sha,require
D=Path(__file__).resolve().parent/'xlsx-name-resubmission-demo'
P={'approved.csv': 'ff76f81609342589b71ec2b18504997202e673e7013fa70c917c1de9a959375e', 'approved.xlsx': '87638d19196e1eed97d7c1157e95032f455643850fc66b240ef71366c2ff7e2f', 'shadowed-global.xlsx': '7a9ed0ca2f15b5d7b1f0ce9cc754dd85f33ddb1fc55683f057cf8ae5f3471062', 'wrong-cache.xlsx': '9505c67f6271d2d83228c804461a6d86498e65be022413a36ed8c8c8c2d22a92', 'wrong-local.xlsx': '3fa5e19079f3df217f0ae059abf811c11d0d8e22f72dde5bf066d77d449d4b32'}
def plan(root,checks):
    p=root/('-'.join(checks)+'.json')
    args=[D/'approved.csv','--require-csv-sha256',P['approved.csv'],'--template-sha256',P['approved.xlsx'],'--sheet','Report']
    for k in checks:args+=['--check',k]
    if 'effective-name-binding' in checks:args+=['--name','Rate']
    result=invoke('examples.xlsx_batch_plan_from_csv',[*args,'--output',p],0,stdlib=True)
    pin=result['plan_sha256'];require(sha(p)==pin,'plan digest')
    return p,pin
def native(p):
    import openpyxl
    a=openpyxl.load_workbook(p);b=openpyxl.load_workbook(p,data_only=True,read_only=True)
    try:return [a['Report']['B1'].value,b['Report']['B1'].value,list(a['Report'].defined_names['Rate'].destinations),list(a.defined_names['Rate'].destinations)]
    finally:a.close();b.close()
def stage(root,label,a,b):
    d=root/label;d.mkdir()
    for name,src in [('report-a.xlsx',a),('report-b.xlsx',b)]:
        shutil.copyfile(D/src,d/name)
    return d
def review(d,p,pin,expected):
    before={f.name:sha(f) for f in d.iterdir()}
    r=invoke('examples.xlsx_batch_review',['--template',D/'approved.xlsx','--stage',d,'--plan',p,'--require-plan-sha256',pin],expected)
    require(before=={f.name:sha(f) for f in d.iterdir()},'stage changed')
    return r
def trial():
    require(all(sha(D/k)==v for k,v in P.items()),"included fixture digest differs")
    with TemporaryDirectory() as temp:
        root=Path(temp)
        legacy,lp=plan(root,['calculation-policy'])
        gate,gp=plan(root,['calculation-policy','effective-name-binding'])
        prior=stage(root,'first','approved.xlsx','wrong-cache.xlsx')
        r=review(prior,gate,gp,1);require([j['status'] for j in r['jobs']]==['match','different'],'prior')
        old=root/'old.json';old.write_text(json.dumps(r,sort_keys=True),encoding='utf8');op=sha(old)
        out=[]
        for label,an,ex,recon,states in [
            ('repaired','approved.xlsx',0,0,['unchanged_accepted','recovered']),
            ('regressed-binding','wrong-local.xlsx',1,1,['regressed','recovered']),
            ('shadow-only','shadowed-global.xlsx',0,1,['changed_still_matching','recovered'])]:
            current=stage(root,label,an,'approved.xlsx');before={f.name:sha(f) for f in current.iterdir()}
            n=native(current/'report-a.xlsx')
            require(n[:2]==['=Rate*2',6],'native formula/cache changed')
            target='$A$2' if label=='regressed-binding' else '$A$1'
            require(n[2]==[('Rates',target)],'native effective target mismatch')
            require(n[3]==[('Rates','$A$2' if label=='shadow-only' else '$A$1')],'native global target mismatch')
            old_view=review(current,legacy,lp,0);new=review(current,gate,gp,ex)
            f=root/'new.json';f.write_text(json.dumps(new,sort_keys=True),encoding='utf8')
            rr=invoke('examples.xlsx_batch_reconcile',['--plan',gate,'--require-plan-sha256',gp,'--prior',old,'--require-prior-sha256',op,'--current',f],recon,stdlib=True)
            require([x['classification'] for x in rr['jobs']]==states and rr['retry_authorized'] is False,'reconciliation')
            require(before=={f.name:sha(f) for f in current.iterdir()},'stage changed')
            out.append({'scenario':label,'legacy_exit':0,'binding_exit':ex,'reconciliation_exit':recon,'native_formula':n[0],'cache':n[1],'local_target':target,'classifications':states})
        require(sha(old)==op and all(sha(D/k)==v for k,v in P.items()),'evidence changed')
        return {'demo_ok':True,'fixtures_unchanged':True,'producer_executed':False,'cases':out}

def main():
    try:
        result=trial()
    except (ImportError,OSError,ValueError,KeyError,TypeError):
        print("demo unavailable: use complete trusted development source and openpyxl 3.1.5")
        return 2
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":raise SystemExit(main())
