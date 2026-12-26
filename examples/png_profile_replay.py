"""Native profile retagging and stripping controls using invented RGB pixels."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from png_profile_receipt import compare


def replay(alternate):
    from PIL import Image,ImageCms
    magick=shutil.which('magick')
    if not magick:raise ValueError('ImageMagick command unavailable')
    if alternate.stat().st_size>1024*1024:raise ValueError('alternate ICC outside profile budget')
    profile=alternate.read_bytes()
    with TemporaryDirectory() as folder:
        root=Path(folder);a=root/'approved.png';b=root/'retagged.png';c=root/'stripped.png'
        srgb=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
        image=Image.new('RGB',(4,1));image.putdata([(120,70,20),(10,180,80),(200,50,210),(128,128,128)])
        image.save(a,icc_profile=srgb);image.save(b,icc_profile=profile)
        subprocess.run([magick,str(a),'-strip','PNG24:'+str(c)],check=True,capture_output=True,timeout=30)
        snapshot={p:p.read_bytes() for p in (a,b,c)}
        results={name:compare(a,p) for name,p in [('original',a),('retagged',b),('stripped',c)]}
        return {'alternate_icc_sha256':hashlib.sha256(profile).hexdigest(),
                'magick':subprocess.check_output([magick,'-version'],text=True).splitlines()[0],
                'results':results,'unchanged_on_review':snapshot=={p:p.read_bytes() for p in snapshot}}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('alternate_rgb_icc',type=Path)
    print(json.dumps(replay(parser.parse_args().alternate_rgb_icc),indent=2))
