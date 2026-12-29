import io,struct,unittest
from examples.tiff_container_receipt import inspect,review

def fixture(endian,big,codec,next_offset=0):
    order=b"II" if endian=="<" else b"MM"
    if big:
        return order+struct.pack(endian+"HHHQ",43,8,0,16)+struct.pack(endian+"QHHQH6xQ",1,259,3,1,codec,next_offset)
    return order+struct.pack(endian+"HI",42,8)+struct.pack(endian+"HHHIH2xI",1,259,3,1,codec,next_offset)

class ContainerTests(unittest.TestCase):
    def test_four_headers(self):
        for e in ("<",">"):
            for big in (False,True):
                raw=fixture(e,big,8); kind="bigtiff" if big else "classic"
                self.assertTrue(review(io.BytesIO(raw),len(raw),kind,[8])["matched"])
                self.assertFalse(review(io.BytesIO(raw),len(raw),kind,[1])["matched"])
                self.assertFalse(review(io.BytesIO(raw),len(raw),kind,[8,8])["matched"])
                self.assertFalse(review(io.BytesIO(raw),len(raw),"classic" if big else "bigtiff",[8])["matched"])
    def test_truncation_cycle_and_header(self):
        valid=fixture("<",True,8)
        for raw in (valid[:-1],fixture("<",True,8,16),fixture(">",False,8,8),
                    valid[:4]+b"\x04\x00"+valid[6:],valid[:8]+b"\0"*8+valid[16:]):
            with self.assertRaises(ValueError):inspect(io.BytesIO(raw),len(raw))
    def test_large_offset_without_allocating_large_file(self):
        # Sparse in-memory stream simulation; no huge image or allocation.
        offset=(1<<32)+16
        raw=fixture("<",True,32946)
        head=raw[:8]+struct.pack("<Q",offset)
        ifd=raw[16:]
        class Sparse:
            def seek(self,pos):self.pos=pos
            def read(self,n):
                if self.pos+n<=len(head):return head[self.pos:self.pos+n]
                if offset<=self.pos and self.pos+n<=offset+len(ifd):
                    return ifd[self.pos-offset:self.pos-offset+n]
                raise AssertionError("unexpected payload read")
        self.assertTrue(review(Sparse(),offset+len(ifd),"bigtiff",[32946])["matched"])
