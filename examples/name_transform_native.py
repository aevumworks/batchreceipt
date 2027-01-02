"""Actual rclone local copy controls; all data invented, targets fresh."""
import argparse,json,subprocess,tempfile
from pathlib import Path
from examples.name_transform_preflight import preflight,review,sha

CASES=[
 ('nfc','unique',{'cafe\u0301.txt':'one','normal.txt':'two'}),
 ('nfc','collision',{'café.txt':'one','cafe\u0301.txt':'two','normal.txt':'three'}),
 ('nfd','unique',{'café.txt':'one','normal.txt':'two'}),
 ('nfd','collision',{'café.txt':'one','cafe\u0301.txt':'two','normal.txt':'three'}),
 ('ascii-lowercase','unique',{'A.txt':'one','B.txt':'two'}),
 ('ascii-lowercase','collision',{'A.txt':'one','a.txt':'two','normal.txt':'three'}),
 ('ascii-lowercase','directory_merge',{'A/one.txt':'one','a/two.txt':'two'}),
]

def replay(binary):
    binary=str(Path(binary).resolve())
    version=subprocess.check_output([binary,'version']).decode().splitlines()[0]
    rows=[]
    with tempfile.TemporaryDirectory() as td:
        for i,(mode,label,files) in enumerate(CASES):
            root=Path(td)/str(i);src=root/'src';dst=root/'dst';src.mkdir(parents=True);dst.mkdir()
            original=[]
            for path,text in files.items():
                p=src/path;p.parent.mkdir(parents=True,exist_ok=True);b=text.encode();p.write_bytes(b);original.append(dict(path=path,sha256=sha(b)))
            raw=json.dumps(dict(transform=mode,files=original),ensure_ascii=False,sort_keys=True).encode()
            policy=preflight(raw,sha(raw))
            result=subprocess.run([binary,'copy',str(src),str(dst),'--config','/dev/null','--transfers','1','--checkers','1','--retries','1','--stats','0','--name-transform','lowercase' if mode=='ascii-lowercase' else mode],capture_output=True,timeout=20)
            delivered=[dict(path=p.relative_to(dst).as_posix(),sha256=sha(p.read_bytes())) for p in dst.rglob('*') if p.is_file()]
            verdict=review(raw,sha(raw),json.dumps(delivered).encode())
            if any(sha((src/r['path']).read_bytes())!=r['sha256'] for r in original):raise ValueError('source changed')
            rows.append(dict(mode=mode,case=label,source_files=len(original),delivered_files=len(delivered),status=result.returncode,preflight=policy['accepted'],review=verdict['matched'],collisions=len(policy['collisions'])))
    return dict(version=version,cases=rows)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('rclone');a=p.parse_args();print(json.dumps(replay(a.rclone),sort_keys=True,indent=2))
