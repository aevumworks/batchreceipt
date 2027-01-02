import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from examples.xmp_face_roster import extract

def fixture(names):
    items="".join(f'<rdf:li rdf:parseType="Resource"><mwg:Type>Face</mwg:Type><mwg:Name>{name}</mwg:Name><mwg:Area rdf:parseType="Resource" stArea:x="0.5" stArea:y="0.5" stArea:w="0.2" stArea:h="0.2" stArea:unit="normalized"/></rdf:li>' for name in names or [])
    region="" if names is None else f'<mwg:Regions rdf:parseType="Resource"><mwg:AppliedToDimensions rdf:parseType="Resource" stDim:w="100" stDim:h="100" stDim:unit="pixel"/><mwg:RegionList><rdf:Bag>{items}</rdf:Bag></mwg:RegionList></mwg:Regions>'
    return f'<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:mwg="http://www.metadataworkinggroup.com/schemas/regions/" xmlns:stArea="http://ns.adobe.com/xmp/sType/Area#" xmlns:stDim="http://ns.adobe.com/xap/1.0/sType/Dimensions#"><rdf:Description rdf:about="">{region}</rdf:Description></rdf:RDF>'.encode()

class TestRoster(unittest.TestCase):
    def test_states(self):
        for names in (None,[],["A"],["B","A","A"],["港口"]):
            self.assertEqual(extract(fixture(names)),{"state":"absent" if names is None else "present","names":sorted(names or [])})
    def test_unsupported(self):
        for raw in (fixture(["A"]).replace(b">Face<",b">Whatever<"), fixture(["A"]).replace(b"mwg:Name",b"mwg:Wrong"),fixture([]).replace(b"<rdf:Bag></rdf:Bag>",b""),b"<!DOCTYPE x><x/>"):
            with self.assertRaises(ValueError):
                extract(raw)
    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            sidecar=Path(d)/"sample.xmp"; plan=Path(d)/"plan.json"
            raw=json.dumps({"state":"present","names":[]}).encode()
            plan.write_bytes(raw); digest=hashlib.sha256(raw).hexdigest()
            for names,status in ((None,1),([],0),(["A"],1),(["港口"],1)):
                source=fixture(names);sidecar.write_bytes(source)
                command=[sys.executable,"-S","-B","-m","examples.xmp_face_roster",str(sidecar),str(plan),"--require-plan-sha256",digest]
                self.assertEqual(subprocess.run(command,capture_output=True).returncode,status)
                self.assertEqual(sidecar.read_bytes(),source)
            self.assertEqual(subprocess.run(command[:-1]+["bad"],capture_output=True).returncode,2)
if __name__=="__main__":
    unittest.main()
