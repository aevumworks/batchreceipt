"""Build the offline mixed Office receipt as a deterministic standalone zipapp."""
import argparse,hashlib,io,zipfile
from pathlib import Path
SOURCE=Path(__file__).resolve().parents[1]
RUNTIME=('batchreceipt.py','LICENSE','examples/office_delivery_review.py',
         'examples/office_picture_alt_receipt.py','examples/pandoc_bibliography_receipt.py',
         'examples/docx_batch_review_core.py','examples/pptx_slide_sequence_receipt.py')
DEMO=('plan.json','delivered/paper-native.docx','delivered/paper-control.docx',
      'delivered/slides-native.pptx','delivered/slides-control.pptx')
ENTRY=b'''import json,sys,zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from examples.office_delivery_review import main,observe
if sys.argv[1:]==["--demo"]:
    # Copy only the fixed, bundled synthetic fixture into a private temp folder.
    names=("plan.json","delivered/paper-native.docx","delivered/paper-control.docx",
           "delivered/slides-native.pptx","delivered/slides-control.pptx")
    with TemporaryDirectory(prefix="office-kit-demo-") as d:
        root=Path(d);(root/"delivered").mkdir()
        with zipfile.ZipFile(sys.argv[0]) as archive:
            for name in names:(root/name).write_bytes(archive.read("demo/"+name))
        result,code=observe(root/"delivered",root/"plan.json","a1f17cc36291d8fc3b1b2d354488aae71f040b5f695d8e6d10bded66d3f1d836")
        print(json.dumps(result,ensure_ascii=False,sort_keys=True))
    raise SystemExit(code)
raise SystemExit(main())
'''

def build(source):
    files={'__main__.py':ENTRY,'examples/__init__.py':b''}
    for name in RUNTIME:
        files[name]=(source/name).read_bytes().replace(b'\r\n',b'\n')
    for name in DEMO:
        files['demo/'+name]=(source/'examples/office-delivery-demo'/name).read_bytes()
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for name,data in sorted(files.items()):
            entry=zipfile.ZipInfo(name,(1980,1,1,0,0,0));entry.create_system=3;entry.external_attr=0o100644<<16
            z.writestr(entry,data)
    return out.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',required=True,type=Path);a=p.parse_args()
    payload=build(SOURCE)
    try:
        with a.out.open('xb') as f:f.write(payload)
    except OSError as exc:p.error(str(exc))
    print(f'{len(payload)} bytes sha256={hashlib.sha256(payload).hexdigest()}')
    return 0
if __name__=='__main__':raise SystemExit(main())
