import io
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile
from examples.pptx_video_receipt import review,sha
from examples.pptx_video_replay import FIX,approved
from examples.pptx_video_volume import rewrite,patch,output_new

class VolumeTest(unittest.TestCase):
    def setUp(self):
        self.raw=(FIX/'correct.pptx').read_bytes()
        self.plan=approved()

    def apply(self,plan):
        raw=json.dumps(plan,sort_keys=True).encode()
        return rewrite(self.raw,sha(self.raw),raw,sha(raw))

    def test_exact_member_and_xml_delta(self):
        # Source shape identities and intended values come from the authored fixture.
        for i,s in enumerate(self.plan):
            for j,m in enumerate(s['videos']):
                m['volume']=[[0,100000],[25000,80000]][i][j]
        output,summary=self.apply(self.plan)
        self.assertEqual(summary,{'changed_slides':2,'changed_videos':3})
        b=json.dumps(self.plan,sort_keys=True).encode()
        self.assertTrue(review(output,b,sha(b))['matched'])
        with ZipFile(io.BytesIO(self.raw)) as old,ZipFile(io.BytesIO(output)) as new:
            self.assertEqual(old.namelist(),new.namelist())
            for name in old.namelist():
                expected=old.read(name)
                if name=='ppt/slides/slide1.xml':
                    expected=expected.replace(b'vol="80000"',b'vol="0"',1)
                    # Only second original 80000 remains.
                    expected=expected.replace(b'vol="80000"',b'vol="100000"',1)
                elif name=='ppt/slides/slide2.xml':
                    expected=expected.replace(b'vol="80000"',b'vol="25000"',1)
                self.assertEqual(new.read(name),expected,name)
        # Recommitting the same plan is strictly idempotent.
        again,s=rewrite(output,sha(output),b,sha(b))
        self.assertEqual(again,output);self.assertEqual(s['changed_videos'],0)

    def test_refuse_outside_scope(self):
        b=json.dumps(self.plan,sort_keys=True).encode()
        for a,p in (('0'*64,sha(b)),(sha(self.raw),'0'*64)):
            with self.assertRaises(ValueError):rewrite(self.raw,a,b,p)
        self.plan[0]['videos'][0]['media_sha256']='0'*64
        with self.assertRaises(ValueError):self.apply(self.plan)
        self.plan=approved();self.plan[0]['videos'][0]['volume']=100001
        with self.assertRaises(ValueError):self.apply(self.plan)

    def test_lexical_namespace_and_quotes(self):
        raw=b'<r xmlns:z="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" mc:Ignorable="z"><z:video><z:cMediaNode vol = \'080000\' x="a &gt; b"><z:tgtEl><z:spTgt spid="7"/></z:tgtEl></z:cMediaNode></z:video></r>'
        self.assertEqual(patch(raw,{'7':1}),raw.replace(b"'080000'",b"'1'"))
        with self.assertRaises(ValueError):patch(raw,{'8':1})

    def test_exclusive_output(self):
        self.plan[0]['videos'][0]['volume']=0
        output,_=self.apply(self.plan)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'received.pptx'
            output_new(path,output)
            self.assertEqual(path.read_bytes(),output)
            with self.assertRaises(FileExistsError):output_new(path,b'unchanged')
            self.assertEqual(path.read_bytes(),output)
        self.assertEqual((FIX/'correct.pptx').read_bytes(),self.raw)
