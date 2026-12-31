import struct,unittest,zlib
from examples.png_description_receipt import SIGNATURE,description

def chunk(k,p):return struct.pack(">I",len(p))+k+p+struct.pack(">I",zlib.crc32(k+p)&0xffffffff)
def source(*items):return SIGNATURE+b"".join(chunk(k,p) for k,p in items)+chunk(b"IEND",b"")

class DescriptionTests(unittest.TestCase):
    def test_distinct_states(self):
        self.assertEqual(description(source()),{"present":False,"value":None})
        self.assertEqual(description(source((b"tEXt",b"Description\0"))),{"present":True,"value":""})
        self.assertEqual(description(source((b"iTXt",b"Description\0\0\0\0\0"+'中文'.encode()))),{"present":True,"value":"中文"})
    def test_refuse_ambiguous(self):
        with self.assertRaises(ValueError):description(source((b"tEXt",b"Description\0x"),(b"tEXt",b"Description\0")))
        with self.assertRaises(ValueError):description(source((b"zTXt",b"Description\0\0"+zlib.compress(b"x"))))
        with self.assertRaises(ValueError):description(source()[:-1])
