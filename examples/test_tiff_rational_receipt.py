import io
import struct
import unittest
from fractions import Fraction
from examples.tiff_rational_receipt import inspect
try:
    from PIL import Image,TiffImagePlugin as T
except ImportError:
    Image=None

def sample(tag,typ,value):
    d=T.ImageFileDirectory_v2(); d.tagtype[tag]=typ; d[tag]=T.IFDRational(value)
    b=io.BytesIO(); Image.new("L",(4,4),67).save(b,"TIFF",tiffinfo=d)
    return b.getvalue()

def native():
    rows=[]
    for field,tag,typ,values in [
        ("x_resolution",282,5,[72,300,Fraction(300,7),4000000000,8000000000,9000000000,10000000000]),
        ("y_resolution",283,5,[96,600,Fraction(601,2),8000000000,9000000000]),
        ("exposure_bias",37380,10,[-1,0,Fraction(1,3),-3000000000,-10000000000])]:
        for value in values:
            data=sample(tag,typ,value)
            f=inspect(data,{field:str(value)})["fields"][field]
            # Independent native reader: exact raw pair, no float coercion.
            with Image.open(io.BytesIO(data)) as im:
                r=im.tag_v2[tag]
                assert (r.numerator,r.denominator)==(f["numerator"],f["denominator"])
                assert im.tobytes()==bytes([67])*16
            rows.append(dict(field=field,expected=str(value),**f))
    return rows

class TestRational(unittest.TestCase):
    def test_bad_header(self):
        with self.assertRaises(ValueError):inspect(b"bad",{"x_resolution":"300"})
    def test_raw_byte_orders(self):
        for e, marker in [("<",b"II"),(">",b"MM")]:
            data=marker+struct.pack(e+"HIHHHIII",42,8,1,282,5,1,26,0)+struct.pack(e+"II",1,0)
            self.assertEqual(inspect(data,{"x_resolution":"300"})["fields"]["x_resolution"]["status"],"nonfinite")
    def test_exif_child_raw(self):
        data=b"II"+struct.pack("<HIHHHIII",42,8,1,34665,4,1,26,0)+struct.pack("<HHHIII",1,37380,10,1,44,0)+struct.pack("<ii",-1,3)
        self.assertTrue(inspect(data,{"exposure_bias":"-1/3"})["matched"])
        self.assertFalse(inspect(data,{"exposure_bias":"1/3"})["matched"])
    @unittest.skipIf(Image is None,"Pillow optional")
    def test_native(self):
        rows=native()
        self.assertEqual(len(rows),17)
        self.assertEqual(sum(r["status"]=="nonfinite" for r in rows),4)
        self.assertEqual(sum(r["status"]=="different" for r in rows),3)
        self.assertEqual(sum(r["status"]=="match" for r in rows),10)
    @unittest.skipIf(Image is None,"Pillow optional")
    def test_absence_and_exact_value(self):
        data=sample(282,5,Fraction(300,7))
        self.assertTrue(inspect(data,{"x_resolution":"300/7"})["matched"])
        self.assertFalse(inspect(data,{"x_resolution":"43"})["matched"])
        self.assertEqual(inspect(data,{"exposure_bias":"0"})["fields"]["exposure_bias"]["status"],"absent")
if __name__=="__main__":
    import json
    print(json.dumps(native(),sort_keys=True,indent=2))
