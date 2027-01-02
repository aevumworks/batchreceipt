import json
import unittest
from examples.name_transform_preflight import preflight,review,sha

def make(mode,paths):
    return json.dumps(dict(transform=mode,files=[dict(path=p,sha256=sha(p.encode())) for p in paths]),ensure_ascii=False).encode()

class TransformTests(unittest.TestCase):
    def test_collision_sources(self):
        for mode,paths in [('nfc',['café','cafe\u0301']),('nfd',['café','cafe\u0301']),('ascii-lowercase',['A','a']),
                           ('ascii-lowercase',['A/one','a/two']),('ascii-lowercase',['A','a/two'])]:
            with self.subTest(mode=mode,paths=paths):
                raw=make(mode,paths);r=preflight(raw,sha(raw))
                self.assertFalse(r['accepted']);self.assertEqual(len(r['collisions']),1)

    def test_actual_mapping_roundtrip(self):
        raw=make('nfc',['cafe\u0301.txt','folder/x'])
        p=preflight(raw,sha(raw));self.assertTrue(p['accepted'])
        observed=[dict(path=m['target'],sha256=m['sha256']) for m in p['mapping']]
        self.assertTrue(review(raw,sha(raw),json.dumps(observed).encode())['matched'])
        observed[0]['sha256']='0'*64
        self.assertEqual(review(raw,sha(raw),json.dumps(observed).encode())['changed'],[observed[0]['path']])

    def test_refusals(self):
        for paths in (['../file'],['x','x'],['file','file/child']):
            raw=make('nfc',paths)
            with self.assertRaises(ValueError):preflight(raw,sha(raw))
        raw=make('ascii-lowercase',['É'])
        with self.assertRaises(ValueError):preflight(raw,sha(raw))
        with self.assertRaises(ValueError):preflight(raw,'0'*64)
