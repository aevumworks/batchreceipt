"""Local python-docx batch retention experiment, isolated child per policy."""
import argparse,gc,hashlib,io,json,subprocess,sys,tempfile,time,weakref
from pathlib import Path
from zipfile import ZipFile

def document_xml(raw):
    with ZipFile(io.BytesIO(raw)) as z:return z.read("word/document.xml")

def child(path,total,policy):
    from docx import Document
    raw=Path(path).read_bytes()
    expected=hashlib.sha256(document_xml(raw)).hexdigest()
    gc.collect()
    if policy=="disabled-control":gc.disable()
    refs=[];live=[];identical=0;started=time.perf_counter()
    try:
        for i in range(total):
            doc=Document(io.BytesIO(raw))
            refs.append(weakref.ref(doc.part.package))
            output=io.BytesIO();doc.save(output)
            identical+=hashlib.sha256(document_xml(output.getvalue())).hexdigest()==expected
            del doc,output
            if policy=="every-4" and (i+1)%4==0:gc.collect()
            if policy=="every-1":gc.collect()
            live.append(sum(ref() is not None for ref in refs))
        elapsed=time.perf_counter()-started
        before=sum(ref() is not None for ref in refs)
        gc.collect()
        after=sum(ref() is not None for ref in refs)
    finally:gc.enable()
    try:
        import resource
        peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_kib=peak if sys.platform.startswith("linux") else None
    except ImportError:peak_kib=None
    return {"policy":policy,"documents":total,"live_packages_peak":max(live),"live_before_final_gc":before,
            "live_after_final_gc":after,"identical_document_xml":identical,"elapsed_seconds":round(elapsed,6),
            "linux_process_peak_rss_kib":peak_kib}

def run(total=24,paragraphs=1800):
    from docx import Document
    if not 4<=total<=48 or not 100<=paragraphs<=3000:raise ValueError("bounded synthetic experiment")
    with tempfile.TemporaryDirectory(prefix="docx-batch-retention-") as td:
        path=Path(td)/"fixture.docx";fixture=Document()
        for i in range(paragraphs):fixture.add_paragraph(f"Item {i}: "+"fictional batch paragraph " * 8)
        fixture.save(path);del fixture
        values=[]
        for policy in ("default","every-4","every-1","disabled-control"):
            q=subprocess.run([sys.executable,"-B",str(Path(__file__).resolve()),"--child",str(path),"--documents",str(total),"--policy",policy],
                             capture_output=True,check=True,timeout=90)
            values.append(json.loads(q.stdout))
    return {"paragraphs":paragraphs,"results":values,"scope":"synthetic_same_document_xml_reload_save"}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--documents",type=int,default=24);p.add_argument("--paragraphs",type=int,default=1800)
    p.add_argument("--child",type=Path);p.add_argument("--policy",choices=["default","every-4","every-1","disabled-control"]);a=p.parse_args()
    r=child(a.child,a.documents,a.policy) if a.child else run(a.documents,a.paragraphs)
    print(json.dumps(r,sort_keys=True,indent=2))
if __name__=="__main__":main()
