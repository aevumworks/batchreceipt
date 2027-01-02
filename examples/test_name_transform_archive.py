import io,json,os,sys,tempfile,unittest
from pathlib import Path
from zipfile import ZipFile
from examples.name_transform_archive import allocation,encode,verify,sha,publish

FIX=Path(__file__).parent/'name-transform-demo'
def make(mode,files):
    return json.dumps(dict(transform=mode,files=[dict(path=p,sha256=sha(b)) for p,b in files.items()]),ensure_ascii=False).encode()

class ArchiveTest(unittest.TestCase):
    def test_actual_downloadable_zip(self):
        raw=(FIX/'collision.json').read_bytes();data=(FIX/'collision-preserved.zip').read_bytes()
        self.assertEqual(verify(data,raw,sha(raw)),dict(matched=True,files=3,changed=[]))
        mapping=allocation(raw,sha(raw))['files']
        self.assertEqual(len({m['target'] for m in mapping}),3)
        self.assertTrue(all('~' in m['target'] for m in mapping if m['source']!='normal.txt'))
        buf=io.BytesIO()
        with ZipFile(io.BytesIO(data)) as z,ZipFile(buf,'w') as out:
            for n in z.namelist():out.writestr(n,b'wrong' if n=='files/normal.txt' else z.read(n))
        self.assertEqual(verify(buf.getvalue(),raw,sha(raw))['changed'],['normal.txt'])

    def test_directory_file_identity_and_reserved_name(self):
        raw=make('ascii-lowercase',{'A':b'file','a/child':b'child','A~'+sha(b'A')[:12]:b'reserved'})
        m=allocation(raw,sha(raw))
        targets={r['source']:r['target'] for r in m['files']}
        dirs={r['source']:r['target'] for r in m['directories']}
        self.assertNotEqual(targets['A'],dirs['a'])
        self.assertTrue(targets['a/child'].startswith(dirs['a']+'/'))
        self.assertEqual(targets['A~'+sha(b'A')[:12]],'a~'+sha(b'A')[:12])
        self.assertNotEqual(targets['A'],targets['A~'+sha(b'A')[:12]])

    def test_deterministic_row_order(self):
        files={'A/One':b'a','a/Two':b'b','a/ONE':b'c'}
        raw=make('ascii-lowercase',files)
        a=allocation(raw,sha(raw))
        raw=make('ascii-lowercase',dict(reversed(list(files.items()))))
        b=allocation(raw,sha(raw))
        a.pop('source_plan_sha256');b.pop('source_plan_sha256')
        self.assertEqual(a,b)

    @unittest.skipUnless(sys.platform.startswith('linux'),'POSIX case-sensitive fixture')
    def test_source_hash_link_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);(root/'A').write_bytes(b'a');(root/'a').write_bytes(b'b')
            raw=make('ascii-lowercase',{'A':b'a','a':b'b'})
            data=encode(root,raw,sha(raw));out=root/'out.zip';publish(out,data)
            with self.assertRaises(FileExistsError):publish(out,b'wrong')
            self.assertEqual(out.read_bytes(),data)
            (root/'A').write_bytes(b'changed')
            with self.assertRaises(ValueError):encode(root,raw,sha(raw))
            (root/'A').unlink();os.symlink('a',root/'A')
            with self.assertRaises(OSError):encode(root,raw,sha(raw))
