"""Try the real TIFF container failure with two tiny captured files, no dependencies."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from scripts.build_zipapp import build

ROOT=Path(__file__).resolve().parents[1]
FIXTURES=ROOT/"examples"/"tiff-container-demo"
PINS={"pillow-requested-big.tif":"fe607adef9dc938c0099b79ac4f406f26729c4e05d4fdc8e14d7ad488b898d08",
      "tifffile-verified-big.tif":"38d261723fcefae224a55033ef58f6bd1048c5ffe77f53d9ddf9d1eb1d2ca618"}

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def replay():
    for name,digest in PINS.items():
        if sha(FIXTURES/name)!=digest:raise ValueError("captured TIFF digest mismatch")
    cases=[
      ("intended-but-classic","pillow-requested-big.tif","bigtiff",[8,8],1),
      ("classic-control","pillow-requested-big.tif","classic",[8,8],0),
      ("verified-bigtiff","tifffile-verified-big.tif","bigtiff",[8,8],0),
      ("missing-page-contract","tifffile-verified-big.tif","bigtiff",[8],1),
      ("wrong-compression-contract","tifffile-verified-big.tif","bigtiff",[8,5],1)]
    with tempfile.TemporaryDirectory(prefix="tiff-container-trial-") as tmp:
        work=Path(tmp);archive=work/"batchreceipt.pyz";archive.write_bytes(build(ROOT))
        all_results=[]
        for entry in (ROOT/"batchreceipt.py",archive):
            results=[]
            for label,name,kind,codes,expected in cases:
                cmd=[sys.executable,"-I","-S",str(entry),"--verify-tiff-container",str(FIXTURES/name),"--container",kind]
                for code in codes:cmd.extend(("--compression",str(code)))
                p=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=20)
                if p.returncode!=expected:raise ValueError("trial verdict mismatch")
                report=json.loads(p.stdout)
                if report["matched"]!=(expected==0):raise ValueError("receipt mismatch")
                results.append({"case":label,"exit":p.returncode,"receipt":report})
            all_results.append(results)
        if all_results[0]!=all_results[1]:raise ValueError("source and portable receipts differ")
    if any(sha(FIXTURES/name)!=digest for name,digest in PINS.items()):
        raise ValueError("fixture changed")
    return {"demo_ok":True,"source_portable_agree":True,"fixture_hashes":PINS,"cases":all_results[0]}

def native_pixels():
    """Optional independent reader confirmation, not needed for the no-install demo."""
    import numpy as np
    from PIL import Image
    original=np.arange(512,dtype=np.uint16).reshape(2,16,16)
    for name,digest in PINS.items():
        if sha(FIXTURES/name)!=digest:raise ValueError("fixture digest")
        with Image.open(FIXTURES/name) as image:
            if image.n_frames!=2:raise ValueError("page count")
            for i in range(2):
                image.seek(i)
                if not np.array_equal(np.asarray(image),original[i]):raise ValueError("decoded pixels")
    return {"files":len(PINS),"pages_each":2,"exact_pixels":True}

if __name__=="__main__":print(json.dumps(replay(),sort_keys=True,indent=2))
