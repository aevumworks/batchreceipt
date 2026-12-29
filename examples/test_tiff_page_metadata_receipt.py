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

    def test_native_equal_values_but_shared_nested_storage(self):
        # Equal fields and pixels do not demonstrate independent page ownership.
        for modes in (("RGB","RGB","RGB"),("RGB","L","RGB"),("L","RGB","L")):
            with self.subTest(modes=modes):
                actual=fixture(modes,True);approved=relocate_synthetic(actual)
                self.assertEqual(pixels(actual),pixels(approved))
                ordinary=review(approved,actual,sha(approved))
                strict=review(approved,actual,sha(approved),require_independent_nested_storage=True)
                self.assertFalse(strict["matched"])
                self.assertTrue(strict["shared_nested_storage"])
                self.assertEqual(ordinary["different_fields"],strict["different_fields"])
                if len(set(modes))==1:
                    self.assertTrue(ordinary["matched"])
                    self.assertEqual(len(strict["shared_nested_storage"]),4)
                    self.assertTrue(all(len(g["owners"])==3 for g in strict["shared_nested_storage"]))
                    with self.assertRaises(ValueError):
                        review(actual,approved,sha(actual),require_independent_nested_storage=True)
                    # In these disposable same-mode bytes, a fixed-length metadata
                    # correction on page 1 leaks to all pages if addresses alias.
                    from PIL import Image
                    def change_first(data):
                        t=TIFF(data);tags,_=t.ifd(t.root);nested,_=t.ifd(tags[34665][2])
                        _,n,offset,_=nested[36867]
                        replacement=b"2026:12:27 10:00:00\0"
                        self.assertEqual(n,len(replacement))
                        edited=bytearray(data);edited[offset:offset+n]=replacement
                        return bytes(edited)
                    def dates(data):
                        with Image.open(io.BytesIO(data)) as im:
                            result=[]
                            for i in range(im.n_frames):
                                im.seek(i);result.append(im.getexif().get_ifd(34665)[36867])
                            return result
                    aliased,isolated=change_first(actual),change_first(approved)
                    self.assertEqual(pixels(aliased),pixels(isolated))
                    self.assertEqual(dates(aliased),["2026:12:27 10:00:00"]*3)
                    self.assertEqual(dates(isolated),["2026:12:27 10:00:00","2026:12:26 10:00:00","2026:12:26 10:00:00"])

                self.assertTrue(review(approved,approved,sha(approved),require_independent_nested_storage=True)["matched"])
                # Give frame 2 independent IFDs but alias precisely the first frame's selected ASCII bytes.
                t=TIFF(approved);first,second_offset=t.ifd(t.root);second,_=t.ifd(second_offset)
                f,_=t.ifd(first[34665][2]);s,_=t.ifd(second[34665][2])
                changed=bytearray(approved)
                struct.pack_into("<I",changed,s[36867][3],f[36867][2])
                changed=bytes(changed)
                self.assertEqual(pixels(changed),pixels(approved))
                self.assertTrue(review(approved,changed,sha(approved))["matched"])
                strict=review(approved,changed,sha(approved),require_independent_nested_storage=True)
                self.assertFalse(strict["matched"])
                self.assertEqual(strict["shared_nested_storage"],[
                    {"kind":"ascii_value","owners":[{"page":1,"field":"datetime_original"},{"page":2,"field":"datetime_original"}]}])
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"a";b=Path(d)/"b";a.write_bytes(approved);b.write_bytes(changed)
            cmd=[sys.executable,"-S","-B","-m","examples.tiff_page_metadata_receipt",str(a),str(b),
                 "--require-approved-sha256",sha(approved)]
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            r=subprocess.run(cmd+["--require-independent-nested-storage"],capture_output=True)
            self.assertEqual(r.returncode,1,r.stderr)
            self.assertEqual(len(json.loads(r.stdout)["shared_nested_storage"]),1)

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
    def test_literal_endian_independent_storage(self):
        for endian,mark in (("<",b"II"),(">",b"MM")):
            def fixture(second_child,second_payload):
                p=lambda fmt,*v:struct.pack(endian+fmt,*v)
                def directory(tag,typ,n,value,next_ifd):
                    return p("HHHIII",1,tag,typ,n,value,next_ifd)
                # Root IFDs 8/26, children 44/62, ASCII values 80/85.
                return (mark+p("HI",42,8)+directory(34665,4,1,44,26)+
                        directory(34665,4,1,second_child,0)+
                        directory(36867,2,5,80,0)+directory(36867,2,5,second_payload,0)+b"DATE\0DATE\0")
            approved=fixture(62,85)
            for candidate,count in ((approved,0),(fixture(44,85),2),(fixture(62,80),1)):
                with self.subTest(endian=endian,count=count):
                    self.assertTrue(review(approved,candidate,sha(approved))["matched"])
                    r=review(approved,candidate,sha(approved),require_independent_nested_storage=True)
                    self.assertEqual(r["matched"],count==0)
                    self.assertEqual(len(r["shared_nested_storage"]),count)

    def test_big_endian_inline_ascii_and_no_metadata(self):
        # A bounded metadata-only classic TIFF directory (not a decodable image).
        a=b"MM"+struct.pack(">HIH",42,8,1)+struct.pack(">HHI",271,2,4)+b"ABC\0"+struct.pack(">I",0)
        b=a.replace(b"ABC\0",b"ABD\0")
        self.assertTrue(review(a,a,sha(a))["matched"])
        with self.assertRaises(ValueError):review(a,a,sha(a),require_independent_nested_storage=True)
        self.assertEqual(review(a,b,sha(a))["different_fields"],[{"page":1,"field":"make","observed_status":"present"}])
        absent=b"MM"+struct.pack(">HIHI",42,8,0,0)
        self.assertFalse(review(a,absent,sha(a))["matched"])
        with self.assertRaises(ValueError):review(absent,absent,sha(absent))
