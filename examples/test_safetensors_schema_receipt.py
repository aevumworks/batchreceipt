import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from examples.safetensors_schema_receipt import compare, MAX_HEADER


@unittest.skipUnless(importlib.util.find_spec("safetensors") and importlib.util.find_spec("numpy"),
                     "optional safetensors and numpy required")
class TensorSchemaTests(unittest.TestCase):
    def test_native_same_size_different_schema(self):
        import numpy as np
        from safetensors.numpy import save_file, load_file
        weights=np.arange(6,dtype=np.float32).reshape(2,3)
        bias=np.zeros(2,dtype=np.float32)
        reference={"linear.weight":weights,"linear.bias":bias}
        cases={
            "same":(reference,0,[],[],[]),
            "rename":({"linear.weighx":weights,"linear.bias":bias},1,["linear.weight"],["linear.weighx"],[]),
            "shape":({**reference,"linear.weight":weights.reshape(3,2)},1,[],[],["linear.weight"]),
            "dtype":({**reference,"linear.weight":weights.astype(np.int32)},1,[],[],["linear.weight"]),
            "values":({**reference,"linear.weight":weights+1},0,[],[],[]),
        }
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);approved=root/"approved.safetensors"
            save_file(reference,str(approved))
            for case,(data,code,missing,added,changed) in cases.items():
                path=root/(case+".safetensors")
                save_file(data,str(path))
                self.assertEqual(len(load_file(str(path))),2)
                self.assertEqual(path.stat().st_size,approved.stat().st_size)
                report=compare(approved,path)
                self.assertEqual(report["matches"],code==0)
                self.assertEqual(report["missing"],missing)
                self.assertEqual(report["added"],added)
                self.assertEqual([row["key"] for row in report["changed"]],changed)
                proc=subprocess.run([sys.executable,"-m","examples.safetensors_schema_receipt",
                                     str(approved),str(path)],capture_output=True)
                self.assertEqual(proc.returncode,code,proc.stderr)
                self.assertEqual(json.loads(proc.stdout),report)
                if case=="values":
                    self.assertFalse(np.array_equal(load_file(str(path))["linear.weight"],weights))

    def test_invalid_and_oversized_header_unavailable(self):
        from safetensors.numpy import save_file
        import numpy as np
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);approved=root/"approved.safetensors"
            save_file({"weight":np.ones(2,dtype=np.float32)},str(approved))
            for data in [b"invalid", (MAX_HEADER+1).to_bytes(8,"little"), approved.read_bytes()[:-1]]:
                bad=root/"bad.safetensors";bad.write_bytes(data)
                proc=subprocess.run([sys.executable,"-m","examples.safetensors_schema_receipt",
                                     str(approved),str(bad)],capture_output=True)
                self.assertEqual(proc.returncode,2,proc.stderr)
                self.assertEqual(proc.stdout,b"")


if __name__=="__main__":
    unittest.main()
