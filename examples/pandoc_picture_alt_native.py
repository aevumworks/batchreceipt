"""Compare exact image descriptions in actual Pandoc DOCX and PPTX outputs."""
import base64,hashlib,io,itertools,json,subprocess,sys,tempfile,zipfile
from xml.etree import ElementTree as ET
from pathlib import Path
from examples.office_picture_alt_receipt import descriptions,review
PNG='iVBORw0KGgoAAAANSUhEUgAAAGAAAABACAIAAABqVuVZAAAA5UlEQVR4nO3bsU3DUBRAUYLoswQTpMgSGYE1EC1KG7EGI2SJFEzAEkzgTGCu7ESxi3Nqf+vp6jW/+JthGJ4Y97z0AGsnUBAoCBQECgIFgYJA4WXpAebbfhxmnPo7nSd9b4OCQEGgIFAQKAgUBAoCBYGCQEGgIFB43GX1a7+bcer98nP3SSaxQUGgIFAQKAgUBAoCBYGCQEGgIFAQKIxeVl/fjjN+9/v9ecMwa2SDgkBBoCBQECgIFAQKAgWBgkBBoCBQECgIFAQKAgWBgkBBoCBQ2Hg3/z8bFAQKAgWBgkBBoCBQuAISVA9/BcZB+wAAAABJRU5ErkJggg=='
CLI=Path(__file__).with_name('office_picture_alt_receipt.py').resolve()

def positive_slide_control(raw,alt):
    """Create a known-description positive control from our synthetic slide."""
    ns='{http://schemas.openxmlformats.org/presentationml/2006/main}'
    out=io.BytesIO();member='ppt/slides/slide1.xml'
    with zipfile.ZipFile(io.BytesIO(raw)) as source,zipfile.ZipFile(out,'w') as target:
        for entry in source.infolist():
            data=source.read(entry)
            if entry.filename==member:
                root=ET.fromstring(data)
                props=[p for pic in root.iter(ns+'pic') for p in pic.findall(ns+'nvPicPr/'+ns+'cNvPr')]
                if len(props)!=1:raise ValueError('expected one synthetic picture')
                props[0].set('descr',alt);data=ET.tostring(root,encoding='utf-8')
            target.writestr(entry,data)
    return out.getvalue()


def run(binary):
    rows=[]
    with tempfile.TemporaryDirectory(prefix='office picture alt ') as tmp:
        root=Path(tmp)
        for alt,title,placement in itertools.product(('Rising bars','三根柱子依次增高',''),('','Chart title'),('figure','inline')):
            image='!['+alt+'](data:image/png;base64,'+PNG+(' "'+title+'"' if title else '')+')'
            (root/'source.md').write_text('# Chart\n\n'+('See '+image+' here.' if placement=='inline' else image)+'\n',encoding='utf-8')
            plan=json.dumps([alt],ensure_ascii=False).encode();(root/'plan.json').write_bytes(plan)
            for kind in ('docx','pptx'):
                target='actual.'+kind
                subprocess.run([binary,'--sandbox','source.md','-o',target],cwd=root,check=True,capture_output=True,timeout=20)
                raw=(root/target).read_bytes();r=review(raw,kind,[alt]);observed=descriptions(raw,kind)
                code=subprocess.run([sys.executable,'-S','-B',str(CLI),kind,'plan.json',target,'--plan-sha256',hashlib.sha256(plan).hexdigest()],cwd=root,capture_output=True,timeout=10)
                if code.returncode!=int(not r['accepted']) or json.loads(code.stdout)!=r or (root/target).read_bytes()!=raw:raise ValueError('CLI disagreement')
                if kind=='pptx' and placement=='figure':
                    correct=positive_slide_control(raw,alt);(root/'control.pptx').write_bytes(correct)
                    args=[sys.executable,'-S','-B',str(CLI),kind,'plan.json','control.pptx','--plan-sha256']
                    for pin,expected_code in ((hashlib.sha256(plan).hexdigest(),0),('0'*64,2)):
                        check=subprocess.run([*args,pin],cwd=root,capture_output=True,timeout=10)
                        if check.returncode!=expected_code:raise ValueError('synthetic positive or digest control rejected')
                    if (root/'control.pptx').read_bytes()!=correct:raise ValueError('control changed')
                rows.append(dict(kind=kind,placement=placement,alt=alt,title=title,receipt=r,
                                 description_kinds=['missing' if v is None else 'exact' if v==alt else 'media-locator' if 'data:image/png;base64,' in v else 'other' for v in observed]))
    return dict(pandoc=subprocess.check_output([binary,'--version'],text=True).splitlines()[0],rows=rows)
if __name__=='__main__':print(json.dumps(run(str(Path(sys.argv[1]).resolve())),sort_keys=True,ensure_ascii=False,indent=2))
