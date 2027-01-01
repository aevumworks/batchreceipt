"""Native replay of a first-video selector, not a media-server scan."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib
from examples.m4b_cover_replay import ff

def artwork(path,w,h,small=False):
    def chunk(t,v):
        return struct.pack(">I",len(v))+t+v+struct.pack(">I",zlib.crc32(t+v)&0xffffffff)
    rows=[]
    for y in range(h):
        row=bytearray([0])
        for x in range(w):
            if small:color=(180,30,50)
            elif (x-48)**2+(y-48)**2<=18**2:color=(18,40,70)
            elif 12<=x<=84 and 12<=y<=84:color=(230,145,40)
            else:color=(20,70,180)
            row.extend(color)
        rows.append(bytes(row))
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b""))

def probe(path):
    p=subprocess.check_output(["ffprobe","-v","error","-select_streams","v","-show_entries","stream=index,codec_name,width,height:stream_disposition=attached_pic,timed_thumbnails","-of","json",str(path)],timeout=15)
    return json.loads(p)["streams"]

def replay():
    results=[]
    with tempfile.TemporaryDirectory(prefix="audiobook-selector-") as td:
        root=Path(td);a=root/"cover.jpg";b=root/"small.jpg"
        for out,w,h,small in [(a,96,96,False),(b,16,16,True)]:
            src=out.with_suffix(".png");artwork(src,w,h,small)
            ff("-i",src,"-frames:v","1","-q:v","2",out)
        silence=root/"silence.m4a";ff("-f","lavfi","-i","anullsrc=r=22050:cl=mono","-t","1","-c:a","aac",silence)
        for label in ("single","mixed","small","two"):
            media=root/(label+".m4b");approved=b if label=="small" else a
            if label=="mixed":
                ff("-i",silence,"-f","lavfi","-i","color=c=black:s=16x16:r=1:d=1","-i",a,
                   "-map","0:a","-map","1:v","-map","2:v","-c:a","copy","-c:v:0","mpeg4","-c:v:1","copy","-disposition:v:1","attached_pic","-f","mp4",media)
            elif label=="two":
                ff("-i",silence,"-i",b,"-i",a,"-map","0:a","-map","1:v","-map","2:v","-c","copy","-disposition:v:0","attached_pic","-disposition:v:1","attached_pic","-f","mp4",media)
            else:
                ff("-i",silence,"-i",approved,"-map","0:a","-map","1:v","-c","copy","-disposition:v:0","attached_pic","-f","mp4",media)
            reference=root/(label+"-approved.png");ff("-i",approved,"-frames:v","1","-pix_fmt","rgba",reference)
            pin=hashlib.sha256(reference.read_bytes()).hexdigest();before=hashlib.sha256(media.read_bytes()).hexdigest()
            streams=probe(media);output=root/(label+"-first.jpg")
            # Exactly the source-level selector flags used in Audiobookshelf v3.0.1.
            ff("-i",media,"-map","0:v:0","-frames:v","1",output)
            refs=[v for v in streams if v["disposition"]["attached_pic"]==1]
            paths=[("first_video",output)]
            if len(refs)==1:
                chosen=root/(label+"-attached.jpg")
                ff("-i",media,"-map",f"0:{refs[0]['index']}","-frames:v","1","-c:v","copy",chosen)
                paths.append(("unique_attachment_copy",chosen))
            if label=="single":
                wrong=root/"wrong-same-size.jpg"
                ff("-f","lavfi","-i","color=c=red:s=96x96:r=1:d=1","-frames:v","1",wrong)
                paths.append(("same_size_wrong_image",wrong))
            for route,extracted in paths:
                cmd=[sys.executable,"-S","-B","-m","examples.m4b_extracted_cover_receipt",str(reference),str(media),str(extracted),
                     "--require-approved-sha256",pin,"--max-mean-error","3","--max-channel-error","50"]
                p=subprocess.run(cmd,capture_output=True,timeout=40)
                report=json.loads(p.stdout)
                expected=1 if label=="two" or label=="mixed" and route=="first_video" or route=="same_size_wrong_image" else 0
                assert p.returncode==expected,(label,route,p.returncode,report)
                assert hashlib.sha256(media.read_bytes()).hexdigest()==before
                results.append({"case":label,"route":route,"streams":streams,"exit":p.returncode,"receipt":report})
                if label=="single" and route=="first_video":
                    # Use explicit pin replacement by flag rather than relying on offsets.
                    bad=cmd.copy();bad[bad.index("--require-approved-sha256")+1]="0"*64
                    p=subprocess.run(bad,capture_output=True,timeout=40);assert p.returncode==2
    return {"ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],"cases":results,"wrong_pin_exit":2}
if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
