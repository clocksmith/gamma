"""Exercise both gates, the command-prefix scorer, and the actual checker on fabricated logits."""
import copy,json,unittest,tempfile
from pathlib import Path
from loop_judge import ROOT,SOURCE,cases,scores,count,baselines,decision,read,grade,FUNCTIONS
import loop_inputs as inputs

def mock():
    rows=[]
    for k,r in cases().items():
        act=r['move']
        ids=r['action'].copy()
        if not act:ids[0]=200004
        rows.append(dict(id=k,argmax=ids,input_hash=r['input_hash'],verb_logit=float(act),
                         top_logit=1.,text_logit=float(not act)))
    return rows

def fail(p,n):
    for j in range(n):
        p[2*j]['argmax'][0]=4321
        p[2*j].update(verb_logit=.1,text_logit=.5)
    return p

def receipt(root,arm,p):
    batches=[]
    for j,w in enumerate(read('input.json')['batches']):
        batches.append(dict(nodes=w['nodes'],sha='0'*64,elapsed_s=1.,projections=176,
               overlaid=0 if arm=='base' else 240 if arm=='teacher' else 196,records=p[j*2:j*2+2]))
    rec=dict(name=arm,after=ROOT,before=ROOT,batches=batches,isolated=[x['argmax'][0] for x in p[:2]])
    if arm in FUNCTIONS:
        prior=read('prior.json')
        chosen={k:z['packets'][arm]['state'] for k,z in prior.items()}
        rec['before']='1'*64
        for key in ('apply','undo'):
            rec[key]=dict(root=rec['before'] if key=='apply' else ROOT,sites=chosen,
                changed=list(range(4,24)),bytes=435200,preflight_s=1.,commit_s=1.,verify_s=1.)
    (root/(arm+'.json')).write_text(json.dumps(rec))

class Test(unittest.TestCase):
    def test_different(self):
        self.assertEqual(read('transcripts.json'),inputs.cases())
        d=cases()
        self.assertEqual([x['complete'] for x in baselines(d).values()],[0,4,12])
        self.assertEqual(len(d),24)
        self.assertEqual(sum(x['move'] for x in d.values()),12)
        self.assertEqual(sum(x['changed'] for x in d.values()),20)
        self.assertEqual(sum(x['nodes'] for x in read('input.json')['batches']),3679)
        self.assertEqual(sum(x['complete'] for x in [scores(d,mock())['exact']]),12)
    def test_bad_tail(self):
        g=cases();p=mock()
        x=next(r for r in p if g[r['id']]['move'])
        x['argmax'][-1]=200004
        sc=scores(g,p)
        self.assertEqual(sc['first']['correct'],24)
        self.assertEqual(sc['exact']['correct'],23)
        self.assertEqual(sc['exact']['other'],[x['id']])
        y=next(r for r in p if not g[r['id']]['move'])
        y['argmax'][1]=1000 # this is beyond the first divergence
        self.assertEqual(scores(g,p)['exact']['correct'],23)
        x['argmax'][3]=-1
        with self.assertRaises(ValueError):scores(g,p)
    def test_bad_pins(self):
        g=cases();p=mock()
        p[1]['input_hash']='7'*64
        with self.assertRaises(ValueError):scores(g,p)
        with self.assertRaises(ValueError):scores(g,mock()[:-1])
        p=mock();p[4]['argmax'][0]=123;p[4]['verb_logit']=2.
        with self.assertRaises(ValueError):scores(g,p)
    def test_gates(self):
        def q(n):return scores(cases(),fail(mock(),n))
        self.assertFalse(decision(dict(base=q(1),teacher=q(0)))['positive'])
        self.assertFalse(decision(dict(base=q(3),teacher=q(0),without=q(0)))['necessary'])
        self.assertTrue(decision(dict(base=q(3),teacher=q(0),without=q(1)))['necessary'])
        trial=dict(base=q(5),teacher=q(2),without=q(4),**{k:q(2) for k in FUNCTIONS})
        self.assertFalse(decision(trial)['signal'])
        trial[FUNCTIONS[-1]]=q(0)
        self.assertTrue(decision(trial)['beat_full'])
    def test_panel(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)
            prior=read('prior.json')
            meta=dict(root=ROOT,revision=SOURCE,targets=120,codes=1292009472,
                        scales=1047808,threads=6,source=dict(model=dict(sha256=prior['4']['sha'])))
            (p/'start.json').write_text(json.dumps(meta))
            (p/'end.json').write_text(json.dumps(dict(root=ROOT,sha='0'*64,elapsed_s=30)))
            receipt(p,'base',fail(mock(),5));receipt(p,'teacher',fail(mock(),5))
            self.assertFalse(grade(p,'end')['tests']['positive'])
            receipt(p,'teacher',fail(mock(),2))
            self.assertTrue(grade(p,'positive')['tests']['positive'])
            with self.assertRaises(ValueError):grade(p,'end')
            receipt(p,'without',fail(mock(),3))
            self.assertTrue(grade(p,'site')['tests']['necessary'])
            packets={k:{a:dict(prior=z['packet'],sha=z['packet'],bytes=21760)
                         for a,z in r['packets'].items()} for k,r in prior.items()}
            (p/'fit.json').write_text(json.dumps(dict(packets=packets)))
            for a in FUNCTIONS:receipt(p,a,fail(mock(),3))
            self.assertFalse(grade(p,'end')['tests']['signal'])
            receipt(p,FUNCTIONS[-1],mock())
            self.assertTrue(grade(p,'end')['tests']['beat_full'])
            (p/'end.json').write_text(json.dumps(dict(root=ROOT,sha='4'*64,elapsed_s=30)))
            with self.assertRaises(ValueError):grade(p,'end')

if __name__=='__main__':unittest.main()
