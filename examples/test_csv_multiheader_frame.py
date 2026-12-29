import hashlib
import importlib.util
from io import StringIO
import unittest
from examples.csv_multiheader_pad import pad
from examples.csv_multiheader_receipt import review
from examples.csv_multiheader_frame import load_frame,review_frame

HEADER="Group,A,A\n,qty,cost\n"
CASES={
    "blank-first":HEADER+"r0,,\nr1,1,2\n",
    "blank-later":HEADER+"r1,1,2\nr0,,\n",
    "nonblank-first":HEADER+"r0,0,\nr1,1,2\n",
}
HAVE=importlib.util.find_spec("pandas") is not None


@unittest.skipUnless(HAVE,"requires pandas")
class FrameReceiptTests(unittest.TestCase):
    def test_native_import_before_export(self):
        import pandas as pd
        for case,data in CASES.items():
            raw=data.encode();pin=hashlib.sha256(raw).hexdigest()
            padded,_=pad(raw,pin)
            for supplied in (raw,padded):
                for engine in ("c","python"):
                    frame=pd.read_csv(StringIO(supplied.decode()),header=[0,1],index_col=0,engine=engine,dtype=str,keep_default_na=False)
                    actual=review_frame(raw,pin,frame)
                    exported=frame.to_csv(lineterminator="\n").encode()
                    self.assertEqual(exported,raw,(case,engine))
                    self.assertTrue(review(raw,exported,pin)["matched"])
                    self.assertEqual(actual["matched"],case!="blank-first",(case,engine,actual))
                    self.assertEqual(actual["observed_rows"],1 if case=="blank-first" else 2)
                    self.assertEqual(actual["index_name_absent"],case!="blank-first")
                    self.assertEqual(actual["missing_rows"],int(case=="blank-first"))

    def test_explicit_loader_and_receiver_controls(self):
        import pandas as pd
        for raw_text in CASES.values():
            raw=raw_text.encode();pin=hashlib.sha256(raw).hexdigest()
            frame=load_frame(raw,pin)
            self.assertTrue(review_frame(raw,pin,frame)["matched"])
            self.assertEqual(len(frame),2)
            self.assertTrue(review(raw,frame.to_csv(lineterminator="\n").encode(),pin)["matched"])
            for changed in (frame.iloc[::-1],frame.iloc[:1],frame.rename_axis("r0"),frame.rename(columns={"cost":"wrong"})):
                self.assertFalse(review_frame(raw,pin,changed)["matched"])
            bad=frame.copy();bad.iloc[0,0]=17
            self.assertFalse(review_frame(raw,pin,bad)["matched"])
            with self.assertRaises(ValueError):review_frame(raw,"0"*64,frame)
            with self.assertRaises(ValueError):load_frame(raw,"0"*64)
        raw=(HEADER+'001,"甲,乙"\n002,00017,\n').encode();pin=hashlib.sha256(raw).hexdigest()
        frame=load_frame(raw,pin)
        self.assertEqual(list(frame.index),["001","002"])
        self.assertEqual(frame.iloc[1,0],"00017")
        self.assertTrue(review_frame(raw,pin,frame)["matched"])

if __name__=="__main__":unittest.main()
