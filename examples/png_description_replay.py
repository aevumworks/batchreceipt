"""Synthetic local PNG metadata delivery; no photo server or user data."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
from PIL import Image,PngImagePlugin,__version__
from examples.png_description_receipt import review
ROOT=Path(__file__).resolve().parents[1]
def replay():
    with tempfile.TemporaryDirectory() as td:
        d=Path(td)
        def write(name,desc,kind="itxt",different=False):
            p=d/(name+".png");im=Image.new("RGB",(32,20),(20,40,60) if not different else (21,40,60))
            info=PngImagePlugin.PngInfo()
            if desc is not None:
                if kind=="itxt":info.add_itxt("Description",desc)
                else:info.add_text("Description",desc)
            im.save(p,pnginfo=info);im.close();return p
        source=write("source","old caption");pin=hashlib.sha256(source.read_bytes()).hexdigest()
        paths={"empty":write("empty",""),"absent":write("absent",None),"old":write("old","old caption"),"unicode":write("unicode","中文"),
               "empty-text":write("empty-text","","text"),"changed-pixel":write("changed-pixel","",different=True)}
        with Image.open(source) as im:im.save(d/"default-save.png")
        paths["default-save"]=d/"default-save.png"
        allpaths=[source,*paths.values()];before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in allpaths}
        cases=[]
        for label,expected,want in [("empty","",0),("absent","",1),("absent",None,0),("old","",1),("unicode","中文",0),("empty-text","",0),("changed-pixel","",1),("default-save","",1)]:
            r=review(source,paths[label],pin,expected)
            args=[sys.executable,"-B","-m","examples.png_description_receipt",str(source),str(paths[label]),"--require-approved-sha256",pin]
            args+=(["--expect-absent"] if expected is None else ["--description",expected])
            run=subprocess.run(args,cwd=ROOT,capture_output=True,check=False)
            assert run.returncode==want and json.loads(run.stdout)==r
            cases.append({"case":label,"expected":expected,"exit":want,**r})
        invalid=[]
        for label,selected,expected_pin in (("wrong-pin",paths["empty"],"0"*64),):
            args=[sys.executable,"-B","-m","examples.png_description_receipt",str(source),str(selected),
                  "--require-approved-sha256",expected_pin,"--description",""]
            run=subprocess.run(args,cwd=ROOT,capture_output=True,check=False)
            assert run.returncode==2 and json.loads(run.stdout)["status"]=="unavailable"
            invalid.append({"case":label,"exit":2})
        assert before=={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in allpaths}
    return {"pillow":__version__,"cases":cases,"unavailable":invalid,"input_bytes_unchanged":True}
if __name__=="__main__":print(json.dumps(replay(),ensure_ascii=True,sort_keys=True,indent=2))
