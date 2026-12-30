import hashlib,importlib.util,json,subprocess,sys,tempfile,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
from examples.xlsx_chart_display_receipt import policy,compare,C
from examples.xlsx_declaration_receipt import compare as combined

class LiteralPolicy(unittest.TestCase):
    def test_literal_absence_and_boolean(self):
        parse=lambda s:policy(ET.fromstring(f'<c:chart xmlns:c="{C}">{s}</c:chart>'))
        self.assertEqual(parse(''),{'plot_visible_only':None,'display_blanks_as':None})
        self.assertEqual(parse('<c:plotVisOnly/>')['plot_visible_only'],True)
        self.assertEqual(parse('<c:plotVisOnly val="false"/><c:dispBlanksAs val="zero"/>'),{'plot_visible_only':False,'display_blanks_as':'zero'})
        for x in ('<c:plotVisOnly/><c:plotVisOnly/>','<c:dispBlanksAs val="unknown"/>','<c:plotVisOnly val="unknown"/>'):
            with self.assertRaises(ValueError):parse(x)

@unittest.skipUnless(importlib.util.find_spec('xlsxwriter') and importlib.util.find_spec('openpyxl'),'native workbook readers required')
class NativeDisplay(unittest.TestCase):
    def test_real_matrix_roundtrip_and_combined(self):
        from examples.xlsx_chart_display_replay import run,make
        r=run();self.assertEqual(r,json.loads(Path(__file__).with_name('xlsx-chart-display-observed.json').read_text()))
        self.assertEqual(len(r['matrix']),36);self.assertEqual(sum(x['matched'] for x in r['matrix']),6)
        self.assertTrue(all(x['binding_equal'] for x in r['matrix']))
        self.assertEqual(sum(x['matched'] for x in r['roundtrips']),2)
        self.assertTrue(all(x['literal_cells_equal'] and x['hidden_row_equal'] and x['binding_equal'] for x in r['roundtrips']))
        self.assertTrue(r['explicit_control']['matched'])
        with tempfile.TemporaryDirectory(prefix='图表 review ') as td:
            p=Path(td);a=p/'a.xlsx';b=p/'b.xlsx';raw=make(True,'span');a.write_bytes(raw);b.write_bytes(make(False,'span'));pin=hashlib.sha256(raw).hexdigest()
            v=compare(a,b,'Report',pin);self.assertEqual(v['changed'],['plot_visible_only']);self.assertTrue(v['binding_equal'])
            r,rc=combined(a,b,'Report',['chart-binding','chart-display'],approved_sha256=pin)
            self.assertEqual(rc,1);self.assertEqual(r['checks']['chart-binding']['status'],'match');self.assertEqual(r['checks']['chart-display']['status'],'different')
            with self.assertRaises(ValueError):combined(a,b,'Report',['chart-display'])
            args=[sys.executable,'-S','-B','-m','examples.xlsx_chart_display_receipt',str(a),str(b),'--sheet','Report','--require-approved-sha256',pin]
            self.assertEqual(subprocess.run(args,capture_output=True).returncode,1)
            b.write_bytes(raw);self.assertEqual(subprocess.run(args,capture_output=True).returncode,0)
            self.assertEqual(subprocess.run(args[:-1]+['0'*64],capture_output=True).returncode,2)
            self.assertEqual(a.read_bytes(),raw)
if __name__=='__main__':unittest.main()
