import importlib.util
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from examples.tiff_page_metadata_receipt import TIFF,review,sha


def fixture(modes,serialized):
    from PIL import Image
    ex=Image.Exif()
    ex[271]="Example Camera"
    ex.get_ifd(0x8769)[36867]="2026:12:26 10:00:00"
    ex.get_ifd(0x8825)[29]="2026:12:26"
    out=io.BytesIO()
    images=[Image.new(m,(40,30),i*40 if m=="L" else (i*40,10,20)) for i,m in enumerate(modes)]
    images[0].save(out,"TIFF",save_all=True,append_images=images[1:],exif=ex.tobytes() if serialized else ex)
    return out.getvalue()


def relocate_synthetic(data):
    """Fixture-specific correction of Pillow's relative child IFD/ASCII offsets."""
    buf=bytearray(data);t=TIFF(data);assert t.endian=="<"
    pos=t.root
    while pos:
        tags,following=t.ifd(pos)
        delta=pos-8
        for pointer,field in ((34665,36867),(34853,29)):
            typ,n,v,location=tags[pointer]
            assert (typ,n)==(4,1)
            child=v+delta
            nested,following_child=t.ifd(child);assert not following_child
            typ,n,v,location_text=nested[field]
            assert typ==2 and n>4
            struct.pack_into("<I",buf,location,child)
            struct.pack_into("<I",buf,location_text,v+delta)
        pos=following
    return bytes(buf)


def pixels(data):
    from PIL import Image
    with Image.open(io.BytesIO(data)) as im:
        out=[]
        for i in range(im.n_frames):
            im.seek(i);out.append((im.mode,im.size,sha(im.tobytes())))
        return out


@unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
class TIFFPageMetadataTests(unittest.TestCase):
    def test_actual_same_pixels_different_page_metadata(self):
        from PIL import Image
        for modes in (("RGB","RGB","RGB"),("RGB","L","RGB"),("L","RGB","L")):
            with self.subTest(modes=modes):
                actual=fixture(modes,True)
                approved=relocate_synthetic(actual)
                self.assertEqual(pixels(actual),pixels(approved))
                self.assertTrue(all(v[0]=="present" for p in TIFF(approved).pages() for v in p.values()))
                with Image.open(io.BytesIO(approved)) as im:
                    for i in range(im.n_frames):
                        im.seek(i);e=im.getexif()
                        self.assertEqual(e.get(271),"Example Camera")
                        self.assertEqual(e.get_ifd(34665)[36867],"2026:12:26 10:00:00")
                        self.assertEqual(e.get_ifd(34853)[29],"2026:12:26")
                result=review(approved,actual,sha(approved))
                self.assertEqual(result["matched"],len(set(modes))==1)
                if not result["matched"]:
                    self.assertEqual({x["page"] for x in result["different_fields"]},{2})
                # Modify exactly one page's approved nested timestamp while preserving pixels.
                t=TIFF(approved);_,second=t.ifd(t.root)
                tags,_=t.ifd(second);nested,_=t.ifd(tags[34665][2])
                _,n,offset,_=nested[36867];changed=bytearray(approved)
                replacement=b"2026:12:27 10:00:00\0"
                self.assertEqual(len(replacement),n)
                changed[offset:offset+n]=replacement
                self.assertEqual(pixels(bytes(changed)),pixels(approved))
                self.assertEqual(review(approved,bytes(changed),sha(approved))["different_fields"],
                    [{"page":2,"field":"datetime_original","observed_status":"present"}])
                object_mode=fixture(modes,False)
                self.assertEqual(pixels(object_mode),pixels(approved))
                self.assertFalse(review(approved,object_mode,sha(approved))["matched"])
                self.assertEqual(len(review(approved,object_mode,sha(approved))["different_fields"]),6)

    def test_cli_and_page_chain_bound(self):
        actual=fixture(("RGB","L","RGB"),True);good=relocate_synthetic(actual)
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a";b=Path(d)/"b";a.write_bytes(good)
            for content,pin,code in ((good,sha(good),0),(actual,sha(good),1),(b"not tiff",sha(good),2),(good,"0"*64,2)):
                b.write_bytes(content)
                r=subprocess.run([sys.executable,"-S","-B","-m","examples.tiff_page_metadata_receipt",str(a),str(b),"--require-approved-sha256",pin],capture_output=True)
                self.assertEqual(r.returncode,code,r.stderr)
                if code in (0,1):self.assertEqual(json.loads(r.stdout)["matched"],code==0)
            t=TIFF(good);n=t.unpack("H",t.root)[0];bad=bytearray(good)
            struct.pack_into("<I",bad,t.root+2+12*n,t.root)
            with self.assertRaises(ValueError):review(good,bytes(bad),sha(good))


class TIFFStructureTests(unittest.TestCase):
    def test_big_endian_inline_ascii_and_no_metadata(self):
        # A bounded metadata-only classic TIFF directory (not a decodable image).
        a=b"MM"+struct.pack(">HIH",42,8,1)+struct.pack(">HHI",271,2,4)+b"ABC\0"+struct.pack(">I",0)
        b=a.replace(b"ABC\0",b"ABD\0")
        self.assertTrue(review(a,a,sha(a))["matched"])
        self.assertEqual(review(a,b,sha(a))["different_fields"],[{"page":1,"field":"make","observed_status":"present"}])
        absent=b"MM"+struct.pack(">HIHI",42,8,0,0)
        self.assertFalse(review(a,absent,sha(a))["matched"])
        with self.assertRaises(ValueError):review(absent,absent,sha(absent))
