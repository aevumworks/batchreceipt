"""Local Sharp/libvips TIFF controls; no Immich server or user photo involved."""
import contextlib,hashlib,json,os,subprocess,tempfile
from pathlib import Path
from PIL import Image,TiffImagePlugin
from PIL.TiffImagePlugin import IFDRational
from examples.preview_signal_receipt import review

SCRIPT=r"""
const sharp=require('sharp');
const crypto=require('crypto');
(async()=> {
 const actual=await sharp(process.argv[1]).removeAlpha().raw().toBuffer();
 await sharp(process.argv[1]).resize(16,16).png().toFile(process.argv[2]);
 console.log(JSON.stringify({raw:crypto.createHash('sha256').update(actual).digest('hex')}));
})().catch(e=>{console.error(e);process.exitCode=1;});
"""
def replay():
    cases=[]
    for compression in ("raw","tiff_lzw","tiff_adobe_deflate"):
        for mode in ("none","empty","valid","version"):
            if compression!="raw" and mode!="none":continue # nested GPS writer only supported on raw fixture path
            with tempfile.TemporaryDirectory() as d:
                source=Path(d,"source.tif");output=Path(d,"preview.png")
                im=Image.new("RGB",(32,32));im.putdata([(x*7,y*7,(x+y)*3) for y in range(32) for x in range(32)])
                info=TiffImagePlugin.ImageFileDirectory_v2()
                if mode!="none":
                    info[34853]={"empty":{},"version":{0:b"\x02\x03\x00\x00"},"valid":{0:b"\x02\x03\x00\x00",1:"N",2:(IFDRational(40),IFDRational(0),IFDRational(0)),3:"E",4:(IFDRational(10),IFDRational(0),IFDRational(0))}}[mode]
                im.save(source,tiffinfo=info,compression=compression)
                with Image.open(source) as got:
                    assert got.tobytes()==im.tobytes()
                    gps=got.getexif().get_ifd(34853)
                    assert len(gps)=={"none":0,"empty":0,"valid":5,"version":1}[mode]
                    assert (34853 in got.getexif())==(mode!="none")
                raw=source.read_bytes()
                output_result=subprocess.run(["node","-e",SCRIPT,str(source),str(output)],check=True,capture_output=True,text=True)
                native=json.loads(output_result.stdout)
                assert native["raw"]==hashlib.sha256(im.tobytes()).hexdigest()
                r=review(raw,output.read_bytes(),hashlib.sha256(raw).hexdigest())
                assert r["outcome"]=="pass"
                black=Path(d,"black.png");Image.new("RGB",(16,16),(0,0,0)).save(black)
                control=review(raw,black.read_bytes(),hashlib.sha256(raw).hexdigest())
                assert control["outcome"]=="review" and source.read_bytes()==raw
                cases.append({"compression":compression,"gps":mode,"native_raw_sha256":native["raw"],"source_signal":r["source"],"preview_signal":r["preview"],"preview":r["outcome"],"black_control":control["outcome"]})
    return cases
if __name__=="__main__":print(json.dumps(replay(),indent=2,sort_keys=True))
