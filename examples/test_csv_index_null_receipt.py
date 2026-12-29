import hashlib
from io import StringIO
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.csv_index_null_receipt import expected, normalize_header, review

PLAN={"index_name":"id","columns":["a","b"],"null_values":{"a":["-"]}}
FIXTURES={
 "basic":"a,b\nx,1,2\ny,-,4\n",
 "literal_minus":"a,b\n-,1,-\ny,-,4\n",
 "quoted_and_blank":"a,b\n\"样本,一\",-,\"x\n-y\"\n002,, -\n",
}


def pin(raw):return hashlib.sha256(raw).hexdigest()


def observation(frame):
    import pandas as pd
    def value(v):return None if pd.isna(v) else v
    return {"columns":list(frame.columns),"index":list(map(value,frame.index)),
            "values":[[value(v) for v in r] for r in frame.itertuples(index=False,name=None)]}


class IndexNullTests(unittest.TestCase):
    def test_literal_fields_explicit_header_and_pin(self):
        original=FIXTURES["literal_minus"].encode()
        a=expected(original,PLAN,pin(original))
        self.assertEqual(a,{"columns":["a","b"],"index":["-","y"],"values":[["1","-"],[None,"4"]]})
        self.assertTrue(review(original,PLAN,pin(original),a)["matched"])
        b={**a,"index":[None,"y"],"values":[["1",None],[None,"4"]]}
        self.assertFalse(review(original,PLAN,pin(original),b)["matched"])
        raw=FIXTURES["quoted_and_blank"].encode()
        self.assertEqual(expected(raw,PLAN,pin(raw))["values"],[[None,"x\n-y"],[""," -"]])
        self.assertEqual(expected(raw,PLAN,pin(raw))["index"],["样本,一","002"])
        self.assertTrue(normalize_header(raw,PLAN,pin(raw)).startswith(b"id,a,b\r\n"))
        for bad in (b"a,b\nx,1\n",b"a,b\nx,1,2\nx,3,4\n",b"id,a,b\nx,1,2\n",b"a,b\n,1,2\n"):
            with self.assertRaises(ValueError):expected(bad,PLAN,pin(bad))
        with self.assertRaises(ValueError):expected(original,PLAN,"0"*64)

    def test_cli(self):
        raw=FIXTURES["literal_minus"].encode()
        good=expected(raw,PLAN,pin(raw))
        with tempfile.TemporaryDirectory() as d:
            a,b,c=[Path(d)/x for x in ("src","plan","obs")]
            a.write_bytes(raw);b.write_text(json.dumps(PLAN),encoding="utf8")
            cmd=[sys.executable,"-S","-B","-m","examples.csv_index_null_receipt",str(a),str(b),str(c),"--require-plan-sha256",pin(b.read_bytes()),"--require-source-sha256"]
            for obs,code in ((good,0),({**good,"index":[None,"y"]},1)):
                c.write_text(json.dumps(obs),encoding="utf8")
                self.assertEqual(subprocess.run(cmd+[pin(raw)],capture_output=True).returncode,code)
            self.assertEqual(subprocess.run(cmd+["0"*64],capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),raw)


@unittest.skipUnless(importlib.util.find_spec("pandas"),"optional pandas")
class NativeIndexNullTests(unittest.TestCase):
    def test_real_index_and_null_scope(self):
        import pandas as pd
        counts={"exact":0,"different":0,"unavailable":0}
        for name,source in FIXTURES.items():
            raw=source.encode()
            for engine in ("c","python"):
                for variant in ("inferred_dict","inferred_list","explicit_dict"):
                    kwargs={"na_values":{"a":["-"]} if variant!="inferred_list" else ["-"],
                            "keep_default_na":False,"dtype":str,"engine":engine}
                    text=raw if variant!="explicit_dict" else normalize_header(raw,PLAN,pin(raw))
                    if variant=="explicit_dict":kwargs["index_col"]="id"
                    try:
                        frame=pd.read_csv(StringIO(text.decode("utf8")),**kwargs)
                    except (AssertionError,TypeError) as exc:
                        self.assertEqual((engine,variant),("python","inferred_dict"))
                        self.assertIsInstance(exc,TypeError if sys.flags.optimize else AssertionError)
                        counts["unavailable"]+=1
                        continue
                    observed=observation(frame)
                    result=review(raw,PLAN,pin(raw),observed)
                    wrong=(name=="literal_minus" and variant=="inferred_list")
                    self.assertEqual(result["matched"],not wrong)
                    counts["different" if wrong else "exact"]+=1
                    if variant=="explicit_dict":self.assertEqual(frame.index.name,"id")
        self.assertEqual(counts,{"exact":13,"different":2,"unavailable":3})
