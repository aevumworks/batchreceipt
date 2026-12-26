"""Compare two trusted portable BatchReceipt applications without installing them."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

BETA_SHA256='562cdc809b301d18117318ab93852fb2e5dc09f52203477103790c5a297d3971'


def probe(app):
    app=Path(app).resolve()
    with tempfile.TemporaryDirectory() as folder:
        root=Path(folder)
        plan=root/'plan.json'; pinned=root/'pinned.json'
        plan.write_text(json.dumps({'version':1,'inputs':[{'id':'a','artifacts':[{'path':'a.txt','kind':'nonempty'}]}]}),encoding='utf-8')
        desired=hashlib.sha256(b'approved').hexdigest()
        pinned.write_text(json.dumps({'version':1,'inputs':[{'id':'a','artifacts':[{'path':'a.txt','kind':'nonempty','expected_sha256':desired}]}]}),encoding='utf-8')
        csv3=root/'three.csv'; csv3.write_text('input_id,path,kind\na,a.txt,nonempty\n',encoding='utf-8')
        csv4=root/'four.csv'; csv4.write_text(f'input_id,path,kind,expected_sha256\na,a.txt,nonempty,{desired}\n',encoding='utf-8')
        script=root/'producer.py'; script.write_text('from pathlib import Path\nimport sys\np=Path(sys.argv[1]); (p/"a.txt").write_bytes(b"observed"); (p/"extra.txt").write_bytes(b"extra")\n',encoding='utf-8')
        def call(args):
            r=subprocess.run([sys.executable,'-I',str(app),*map(str,args)],cwd=root,capture_output=True,text=True,timeout=30)
            return r.returncode
        def run(name,contract,*flags):
            stage=root/name
            status=call(['--contract',contract,'--stage',stage,*flags,'--',sys.executable,script,'{out}'])
            return {'exit':status,'stage_created':stage.exists()}
        output={'version':call(['--version']),'demo':call(['--demo']),
                'compile_three':call(['--compile-contract',csv3,'--out',root/'three.json']),
                'compile_four':call(['--compile-contract',csv4,'--out',root/'four.json']),
                'validate_contract':call(['--validate-contract',plan]),
                'ordinary_extra':run('ordinary',plan),
                'digest_mismatch':run('digest',pinned),
                'exact_inventory':run('exact',plan,'--exact-stage'),
                'correct_contract_pin':run('correctpin',plan,'--require-contract-sha256',hashlib.sha256(plan.read_bytes()).hexdigest()),
                'wrong_contract_pin':run('wrongpin',plan,'--require-contract-sha256','0'*64),
                'verify_existing_with_extra':call(['--verify-stage','--contract',plan,'--stage',root/'ordinary'])}
        return output


def replay(beta, dev):
    if hashlib.sha256(Path(beta).read_bytes()).hexdigest()!=BETA_SHA256:
        raise ValueError('beta.2 zipapp does not match published digest')
    return {'beta2':probe(beta),'development':probe(dev)}


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('usage: python examples/preview_capability_replay.py VERIFIED_BETA.pyz TRUSTED_DEV.pyz')
    print(json.dumps(replay(*sys.argv[1:]),indent=2))
