import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from png_profile_receipt import compare


@unittest.skipUnless(importlib.util.find_spec('PIL'),'optional Pillow dependency')
class PNGProfileReceiptTests(unittest.TestCase):
    def test_profile_absence_and_changed_pixels_are_independent(self):
        from PIL import Image,ImageCms
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);a=root/'approved.png';b=root/'stripped.png';c=root/'changed.png'
            profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
            image=Image.new('RGB',(4,1));image.putdata([(120,70,20),(10,180,80),(200,50,210),(128,128,128)])
            image.save(a,icc_profile=profile);image.save(b)
            image.putpixel((0,0),(121,70,20));image.save(c,icc_profile=profile)
            snapshot={p:p.read_bytes() for p in (a,b,c)}
            for path,raw,icc,color,n in [(a,True,True,True,0),(b,True,False,None,None),(c,False,True,False,1)]:
                got=compare(a,path)
                self.assertEqual((got['raw_rgb_matches'],got['profile_matches'],got['managed_rgb_matches'],got['managed_changed_pixels']),(raw,icc,color,n))
                for policy,matched in [('profile',icc),('managed-rgb',color)]:
                    run=subprocess.run([sys.executable,'examples/png_profile_receipt.py',str(a),str(path),'--require',policy],capture_output=True,text=True)
                    self.assertEqual(run.returncode,2 if matched is None else int(not matched),run.stderr)
                    self.assertEqual(json.loads(run.stdout)['matched'],matched)
            self.assertEqual(snapshot,{p:p.read_bytes() for p in snapshot})
