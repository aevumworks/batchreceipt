import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from dxf_insert_line_receipt import inspect


@unittest.skipUnless(importlib.util.find_spec('ezdxf'),'optional ezdxf unavailable')
class DXFInsertLineTests(unittest.TestCase):
    def test_actual_block_geometry_and_instance_transform_are_distinct(self):
        import ezdxf
        with TemporaryDirectory() as folder:
            root=Path(folder);paths=[];raw=[];results=[]
            for name,points,scales,rows in (
                ('approved',((0,0),(3,4)),(2,3),1),
                ('wrong',((0,0),(3,4)),(1,3),1),
                ('equivalent',((-1,-2),(5,6)),(1,1.5),1),
                ('array',((0,0),(3,4)),(2,3),2),
            ):
                doc=ezdxf.new('R2010',units=4);block=doc.blocks.new('SYNTH',base_point=(1,2,0))
                block.add_line(*points)
                insert=doc.modelspace().add_blockref('SYNTH',(10,20,0),dxfattribs={'xscale':scales[0],'yscale':scales[1],
                    'rotation':90,'row_count':rows,'row_spacing':10})
                p=root/(name+'.dxf');doc.saveas(p);paths.append(p)
                saved=ezdxf.readfile(p);member=list(saved.blocks['SYNTH'])[0]
                raw.append((tuple(member.dxf.start),tuple(member.dxf.end)))
                snapshot=p.read_bytes()
                # Independent rotate/scale reasoning from fixed fixture values:
                # (-1,-2)*2,3 -> (6,-2) after 90 degrees + (10,20).
                cmd=[sys.executable,'examples/dxf_insert_line_receipt.py',str(p),'--insert-handle',insert.dxf.handle,
                     '--insunits','4','--start','16','18','--end','4','24','--tolerance','0.000001']
                proc=subprocess.run(cmd,capture_output=True,text=True)
                code=2 if rows==2 else 1 if name=='wrong' else 0
                self.assertEqual(proc.returncode,code,proc.stderr)
                if code!=2:
                    report=json.loads(proc.stdout);results.append(report)
                    self.assertEqual(json.loads(json.dumps(inspect(p,insert.dxf.handle,4,(16,18),(4,24),1e-6))),report)
                with self.assertRaises(ValueError):inspect(p,insert.dxf.handle,6,(16,18),(4,24),1e-6)
                self.assertEqual(p.read_bytes(),snapshot)
            self.assertEqual(raw[0],raw[1]);self.assertNotEqual(raw[0],raw[2])
            self.assertEqual([r['matches'] for r in results],[True,False,True])
            self.assertEqual([r['start'] for r in results],[[16.0,18.0],[16.0,19.0],[16.0,18.0]])
            self.assertEqual([r['end'] for r in results],[[4.0,24.0],[4.0,22.0],[4.0,24.0]])
