"""Reproduce eight M4B cover-delivery cases using synthetic silence and solid PNGs."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from examples.m4b_cover_receipt import inspect

def png(path,w,h,rgba):
    def chunk(typ,data):
        return struct.pack(">I",len(data))+typ+data+struct.pack(">I",zlib.crc32(typ+data)&0xffffffff)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,6,0,0,0))+
        chunk(b"IDAT",zlib.compress((b"\x00"+bytes(rgba)*w)*h))+chunk(b"IEND",b""))

def ff(*args):
    return subprocess.run(["ffmpeg","-v","error","-nostdin",*map(str,args)],check=True,
        capture_output=True,timeout=20).stdout

def replay():
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        for name,w,h,color in [('approved',32,32,(255,80,0,255)),('wrong',32,32,(0,60,255,255)),
                ('alpha',32,32,(255,80,0,128)),('reshaped',16,64,(255,80,0,255))]:
            png(d/(name+'.png'),w,h,color)
        plain=d/'plain.m4b'
        ff("-f","lavfi","-i","anullsrc=r=16000:cl=mono","-t","2","-c:a","aac",plain)
        for name in ('approved','wrong','alpha','reshaped'):
            ff("-i",plain,"-i",d/(name+'.png'),"-map","0:a","-map","1:v","-c","copy","-disposition:v:0","attached_pic",d/(name+'.m4b'))
        approved=d/'approved.m4b'
        ff("-i",approved,"-map","0:a","-c","copy",d/'stripped.m4b')
        ff("-i",approved,"-map","0","-c","copy",d/'retained.m4b')
        ff("-i",plain,"-i",d/'approved.png',"-i",d/'wrong.png',"-map","0:a","-map","1:v","-map","2:v",
            "-c","copy","-disposition:v:0","attached_pic","-disposition:v:1","attached_pic",d/'duplicate.m4b')
        ref=d/'approved.png'
        expected={"count":1,"width":32,"height":32,
            "rgba_sha256":hashlib.sha256(bytes((255,80,0,255))*1024).hexdigest()}
        assert inspect(ref,False)==expected
        pin=hashlib.sha256(ref.read_bytes()).hexdigest()
        for name in ('approved','retained','plain','stripped','wrong','duplicate','alpha','reshaped'):
            path=d/(name+'.m4b')
            before=hashlib.sha256(path.read_bytes()).hexdigest()
            audio=ff("-i",path,"-map","0:a","-f","hash","-hash","sha256","-").decode().strip()
            p=subprocess.run([sys.executable,str(Path(__file__).with_name('m4b_cover_receipt.py')),str(ref),str(path),
                "--require-approved-sha256",pin],capture_output=True,timeout=30)
            report=json.loads(p.stdout)
            assert p.returncode==(0 if name in ('approved','retained') else 1),report
            assert before==hashlib.sha256(path.read_bytes()).hexdigest()
            rows.append({"case":name,"audio":audio,"receipt":report,"exit":p.returncode})
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('m4b_cover_receipt.py')),str(ref),str(approved),
            "--require-approved-sha256","0"*64],capture_output=True,timeout=30)
        assert p.returncode==2
        assert len({row['audio'] for row in rows})==1
        assert rows[-1]['receipt']['actual']['rgba_sha256']==expected['rgba_sha256']
        assert rows[-1]['receipt']['actual']['width']!=expected['width']
        return {"ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True).splitlines()[0],"cases":rows,"wrong_approval_exit":p.returncode}
if __name__=="__main__":
    print(json.dumps(replay(),sort_keys=True,indent=2))
