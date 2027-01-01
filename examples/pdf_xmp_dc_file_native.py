"""Native PDF file acceptance with invented XMP metadata and pinned rosters."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from examples.pdf_xmp_dc_receipt import inspect_packet,RDF,DC,LANG,SHAPES
from examples.pdf_xmp_dc_file import compare
def packet(rows):
    root=ET.Element(RDF+"RDF"); d=ET.SubElement(root,RDF+"Description",{RDF+"about":""})
    for prop,kind,val in rows:
        if kind=="attribute":d.set(DC+prop,val);continue
        n=ET.SubElement(d,DC+prop); a=ET.SubElement(n,RDF+SHAPES[prop]);v=ET.SubElement(a,RDF+"li")
        if prop=="title":v.set(LANG,"x-default")
        v.text=val
    return ET.tostring(root,encoding="utf-8")
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replay():
    import pypdf
    from pypdf import PdfWriter
    rows=[]
    old=[("title","attribute","夜雨"),("creator","attribute","作者 A")]
    new=[("title","canonical","新标题"),("creator","canonical","作者 B")]
    empty=packet([])
    with tempfile.TemporaryDirectory() as t:
      p=Path(t)/"sample.pdf";a=Path(t)/"approved.json"
      for label,raw,expected in [
        ("legacy-approved",packet(old),packet(old)),
        ("canonical-approved",packet(new),packet(new)),
        ("stale-legacy",packet(old+new),packet(new)),
        ("wrong-title",packet([("title","canonical","错标题"),new[1]]),packet(new)),
        ("cleared",empty,empty),("absent",None,empty),
        ("same-count-wrong-value",packet([new[0],("creator","canonical","作者 A")]),packet(new)),
        ("wrong-representation",packet([("title","attribute","新标题"),new[1]]),packet(new))]:
        w=PdfWriter();w.add_blank_page(72,72)
        if raw is not None:w.xmp_metadata=raw
        w.write(p)
        a.write_text(json.dumps(inspect_packet(expected),ensure_ascii=False),encoding="utf-8")
        before=(digest(p),digest(a));r=compare(p,a,*before)
        cmd=[sys.executable,"-B","-m","examples.pdf_xmp_dc_file",str(p),str(a),"--require-pdf-sha256",before[0],"--require-approved-sha256",before[1]]
        cli=subprocess.run(cmd,capture_output=True,text=True)
        assert cli.returncode==int(not r["matches"]) and json.loads(cli.stdout)==r and before==(digest(p),digest(a))
        bad=subprocess.run(cmd[:-1]+["0"*64],capture_output=True,text=True)
        assert bad.returncode==2 and json.loads(bad.stdout)["status"]=="evidence_unavailable"
        rows.append({"case":label,**r,"bad_pin_rejected":True})
    return {"pypdf":pypdf.__version__,"cases":rows}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
