import hashlib,json,subprocess,sys,tempfile,unittest
from pathlib import Path
from examples.office_delivery_review import observe,validate

ROOT=Path(__file__).resolve().parent
DEMO=ROOT/'office-delivery-demo'
PIN='a1f17cc36291d8fc3b1b2d354488aae71f040b5f695d8e6d10bded66d3f1d836'
FILES={'paper-control.docx':'96063d96f5fb7b997d8f33c36361b13f1236d8a1ee95beca7e0f09d1bf1b4489',
       'paper-native.docx':'5f000f372b8104449bd73a4d6133b509d09dd13d938f154a0cecea659769f917',
       'slides-control.pptx':'1a2c03c4e4d06d9ff7831824546e381a9ad4a8d97b0e9cef6f13f5489e061003',
       'slides-native.pptx':'d5b10821cd933132877491c4e5ee1b0f0ddef3a108f1421c60c0ca7d520a482b'}

def sha(raw):return hashlib.sha256(raw).hexdigest()

class DeliveryTests(unittest.TestCase):
    def test_actual_native_demo(self):
        stage=DEMO/'delivered';plan=DEMO/'plan.json'
        before={p.name:sha(p.read_bytes()) for p in stage.iterdir()}
        self.assertEqual(before, FILES);self.assertEqual(sha(plan.read_bytes()),PIN)
        r,code=observe(stage,plan,PIN)
        self.assertEqual(code,1);self.assertFalse(r['accepted'])
        self.assertEqual([j['status'] for j in r['jobs']],['different','match','different','match','missing'])
        self.assertEqual([c['status'] for c in r['jobs'][0]['checks']],['match','different'])
        self.assertEqual(r['jobs'][0]['checks'][1]['receipt']['redundant_space_positions'],[0,1])
        self.assertEqual(r['jobs'][2]['checks'][0]['receipt']['different_description_positions'],[0])
        self.assertFalse(r['producer_executed'])
        cmd=[sys.executable,'-S','-B','-m','examples.office_delivery_review','--stage',str(stage),'--plan',str(plan),'--plan-sha256',PIN]
        child=subprocess.run(cmd,cwd=ROOT.parent,capture_output=True,timeout=15)
        self.assertEqual(child.returncode,1);self.assertEqual(json.loads(child.stdout),r)
        self.assertEqual({p.name:sha(p.read_bytes()) for p in stage.iterdir()},before);self.assertEqual(sha(plan.read_bytes()),PIN)
    def test_good_subset_and_unavailable(self):
        approved=json.loads((DEMO/'plan.json').read_bytes())
        approved['jobs']=[j for j in approved['jobs'] if 'control' in j['id']]
        with tempfile.TemporaryDirectory(prefix='office batch 中文 ') as t:
            root=Path(t);stage=root/'delivered';stage.mkdir();plan=root/'plan.json'
            for j in approved['jobs']:(stage/j['file']).write_bytes((DEMO/'delivered'/j['file']).read_bytes())
            raw=json.dumps(approved).encode();plan.write_bytes(raw);pin=sha(raw)
            self.assertEqual(observe(stage,plan,pin)[1],0)
            with self.assertRaises(ValueError):observe(stage,plan,'0'*64)
            (stage/'paper-control.docx').write_bytes(b'not an office file')
            self.assertEqual(observe(stage,plan,pin)[1],2)
            (stage/'paper-control.docx').write_bytes(b'')
            self.assertEqual(observe(stage,plan,pin)[1],1)
    def test_plan_rejects_unowned_or_ambiguous_checks(self):
        cases=[{'pictures':[]},{'unknown':['x']},{'bibliography':[{'label':'[1]','body':'a'}]}]
        for checks in cases:
            with self.assertRaises(ValueError):validate({'schema':'batchreceipt.office-delivery.v1','jobs':[{'id':'a','file':'a.pptx','checks':checks}]})
        original=json.loads((DEMO/'plan.json').read_bytes())
        original['jobs'][1]['file']=original['jobs'][0]['file']
        with self.assertRaises(ValueError):validate(original)
if __name__=='__main__':unittest.main()
