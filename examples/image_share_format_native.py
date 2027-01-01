"""Real local Sharp and Pillow encodings, deliberately varied filename suffixes."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
from PIL import Image
from examples.image_share_format_receipt import batch

WRITE=r"""
const sharp=require("sharp");
(async()=>{
 const input=process.argv[1],out=process.argv[2],kind=process.argv[3];
 const im=sharp(input);
 await im.toFormat(kind).toFile(out);
})().catch(e=>{console.error(e);process.exitCode=1});
"""
CHECK=r"""
const sharp=require("sharp");
(async()=>{
 const input=process.argv[1],metadata=await sharp(input).metadata();
 const decoded=await sharp(input).raw().toBuffer({resolveWithObject:true});
 console.log(JSON.stringify({format:metadata.format.toUpperCase(),dimensions:[decoded.info.width,decoded.info.height]}));
})().catch(e=>{console.error(e);process.exitCode=1});
"""
def replay():
    observations=[]
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for size in (16,37):
            source=root/"source.png";im=Image.new("RGB",(size,size))
            im.putdata([(x*7%256,y*11%256,(x+y)*13%256) for y in range(size) for x in range(size)])
            im.save(source)
            for writer in ("pillow","sharp"):
                for kind in ("jpeg","png","webp"):
                    original=root/("encoded."+kind)
                    if writer=="pillow":im.save(original,format=kind.upper())
                    else:subprocess.run(["node","-e",WRITE,str(source),str(original),kind],check=True,capture_output=True)
                    raw=original.read_bytes();aliases=[]
                    for suffix in ("jpg","png","webp"):
                        path=root/("share-preview."+suffix);path.write_bytes(raw);aliases.append(path)
                    r=batch(aliases+[root/"missing.jpg"])
                    assert r["outcome"]=="unavailable" and r["known_mismatch"]
                    for f,ob in zip(aliases,r["files"]):
                        meta=json.loads(subprocess.run(["node","-e",CHECK,str(f)],check=True,capture_output=True,text=True).stdout)
                        assert meta["format"]==kind.upper()==ob["signature"] and meta["dimensions"]==ob["dimensions"]==[size,size]
                        assert f.read_bytes()==raw and ob["decoded"]
                        observations.append({"size":size,"writer":writer,"encoded":kind,"declared":ob["declared"],"signature":ob["signature"],"status":ob["status"],"independent_decoder":meta["format"]})
    return observations
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
