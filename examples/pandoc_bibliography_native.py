"""Measure actual DOCX bibliography separators in local synthetic citations."""
import hashlib,io,itertools,json,subprocess,sys,tempfile,zipfile
from pathlib import Path
from examples.pandoc_bibliography_receipt import paragraphs,review
RECEIPT=Path(__file__).with_name("pandoc_bibliography_receipt.py").resolve()


def checked_cli(root,raw,plan):
    # Create a positive control ONLY from our local synthetic DOCX.
    # The native template contains one standalone space run per entry.
    # Keep every other ZIP member unchanged and verify a separate reader.
    member='word/document.xml'
    before=b'<w:r><w:t xml:space="preserve"> </w:t></w:r><w:r><w:t xml:space="preserve">\t</w:t></w:r>'
    after=b'<w:r><w:t xml:space="preserve">\t</w:t></w:r>'
    output=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as source,zipfile.ZipFile(output,'w') as target:
        xml=source.read(member)
        if xml.count(before)!=len(plan):raise ValueError('unexpected fixture space run')
        for entry in source.infolist():
            data=xml.replace(before,after) if entry.filename==member else source.read(entry)
            target.writestr(entry,data)
    correct=output.getvalue();(root/'control.docx').write_bytes(correct)
    approved=json.dumps(plan,separators=(',',':')).encode()
    (root/'plan.json').write_bytes(approved);pin=hashlib.sha256(approved).hexdigest()
    cmd=[sys.executable,'-S','-B',str(RECEIPT),'plan.json']
    for file,hash_value,code in [('actual.docx',pin,1),('control.docx',pin,0),('control.docx','0'*64,2)]:
        run=subprocess.run([*cmd,file,'--plan-sha256',hash_value],cwd=root,capture_output=True,timeout=10)
        if run.returncode!=code:raise ValueError('CLI status differs from approved fixture plan')
        report=json.loads(run.stdout)
        if code==1 and report['redundant_space_positions']!=list(range(len(plan))):raise ValueError('missing rejected positions')
        if code==0 and not report['accepted']:raise ValueError('positive control rejected')
    if (root/'actual.docx').read_bytes()!=raw or (root/'control.docx').read_bytes()!=correct:raise ValueError('read-only receipt changed input')


def run(binary):
    rows=[];digest=hashlib.sha256()
    with tempfile.TemporaryDirectory(prefix='bibliography fixture ') as tmp:
        root=Path(tmp)
        for alignment,count,kind in itertools.product(('flush','margin'),(1,3,12),('bracket','dot')):
            prefix,suffix=('[',']') if kind=='bracket' else ('','.')
            style=f'''<style xmlns="http://purl.org/net/xbiblio/csl" class="in-text" version="1.0"><info><title>Local fixture</title><id>https://example.invalid/local-fixture</id><updated>2020-01-01T00:00:00Z</updated></info><citation><layout prefix="[" suffix="]"><text variable="citation-number"/></layout></citation><bibliography second-field-align="{alignment}"><layout><text variable="citation-number" prefix="{prefix}" suffix="{suffix}"/><text variable="title"/></layout></bibliography></style>'''
            titles=[f'Local fixture title {i:02d}' for i in range(1,count+1)]
            (root/'style.csl').write_text(style,encoding='utf-8');(root/'refs.bib').write_text('\n'.join(f'@article{{k{i},title={{{title}}},year={{2025}}}}' for i,title in enumerate(titles,1)),encoding='utf-8')
            (root/'source.md').write_text('See ['+'; '.join(f'@k{i}' for i in range(1,count+1))+'].\n',encoding='utf-8')
            args=[binary,'--sandbox','source.md','--citeproc','--bibliography=refs.bib','--csl=style.csl']
            subprocess.run([*args,'-o','actual.docx'],cwd=root,check=True,capture_output=True,timeout=20)
            raw=(root/'actual.docx').read_bytes();actual=paragraphs(raw);labels=[f'{prefix}{i}{suffix}' for i in range(1,count+1)];expected=[label+'\t'+title for label,title in zip(labels,titles)]
            plain=subprocess.check_output([*args,'-t','plain'],cwd=root,text=True,timeout=20);control=[label+' '+title for label,title in zip(labels,titles)]
            plan=[{'label':label,'body':title} for label,title in zip(labels,titles)]
            receipt=review(raw,plan)
            checked_cli(root,raw,plan)
            if receipt['accepted']!=(actual==expected):raise ValueError('receipt disagreement')
            row=dict(alignment=alignment,count=count,kind=kind,paragraphs=len(actual),exact=actual==expected,redundant_spaces=sum(a==label+' \t'+title for a,label,title in zip(actual,labels,titles)),plain_separator_present=all(c in plain.splitlines() for c in control))
            rows.append(row);digest.update(json.dumps([row,actual],sort_keys=True,separators=(',',':')).encode())
    return dict(pandoc=subprocess.check_output([binary,'--version'],text=True).splitlines()[0],rows=rows,observation_sha256=digest.hexdigest())

if __name__=='__main__':print(json.dumps(run(str(Path(sys.argv[1]).resolve())),sort_keys=True,indent=2))
