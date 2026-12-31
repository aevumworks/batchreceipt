"""Native Pandoc reader on invented ordinary LaTeX text and empty macros."""
import argparse,hashlib,itertools,json,subprocess
from examples.pandoc_paragraph_receipt import review

def run(binary):
    version=subprocess.run([binary,'--version'],capture_output=True,text=True,check=True).stdout.splitlines()[0]
    results=[]
    macros=[(r'\newcommand{\emptytag}[1]{}',r'\emptytag{x}'),(r'\newcommand{\emptytag}{}',r'\emptytag'),(r'\def\emptytag{}',r'\emptytag')]
    for (definition,macro),text,mode in itertools.product(macros,[('First sentence','continues here.'),('Alpha 007','beta 2.50.')],('middle','suffix','prefix','double','indented','blank-line','comment','ordinary-newline')):
        a,b=text
        if mode=='middle':body=f'{a}\n{macro}\n{b}'
        elif mode=='suffix':body=f'{a} {macro}\n{b}'
        elif mode=='prefix':body=f'{a}\n{macro} {b}'
        elif mode=='double':body=f'{a}\n{macro}\n{macro}\n{b}'
        elif mode=='indented':body=f'{a}\n  {macro}\n{b}'
        elif mode=='comment':body=f'{a}\n% annotation\n{macro}\n{b}'
        elif mode=='blank-line':body=f'{a}\n\n{b}'
        else:body=f'{a}\n{b}'
        plan=[a,b] if mode=='blank-line' else [a+' '+b]
        source=definition+'\n'+body+'\n'
        p=subprocess.run([binary,'--sandbox','-f','latex','-t','json'],input=source,text=True,capture_output=True,check=True,timeout=10)
        results.append(dict(macro=definition,mode=mode,text=text,report=review(plan,json.loads(p.stdout))))
    return dict(pandoc=version,cases=len(results),text_matches=sum(r['report']['text_matches'] for r in results),paragraph_mismatches=sum(not r['report']['matched'] for r in results),by_mode={m:sum(r['mode']==m and not r['report']['matched'] for r in results) for m in sorted({r['mode'] for r in results})},rows_sha256=hashlib.sha256(json.dumps(results,sort_keys=True,separators=(',',':')).encode()).hexdigest())
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pandoc');a=p.parse_args();print(json.dumps(run(a.pandoc),sort_keys=True,indent=2))
