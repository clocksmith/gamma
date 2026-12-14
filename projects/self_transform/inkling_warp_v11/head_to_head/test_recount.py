"""Run a complete artificial group tree through the separate scorers and recount."""
import json,unittest,tempfile
from pathlib import Path
import recount as h
from test_signed import synthetic
import decision_check as cs
import query_score as qr

def dump(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,allow_nan=False))

def lines(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(''.join(json.dumps(v,allow_nan=False)+'\n' for v in x))

def fixture(root):
    cases,train,base,signed,ret=synthetic()
    du,wh,sh,qu=(root/a for a in ('duel','signed','coupling','query'))
    panels={}
    keep=[dict(id=r['id'],gold=r['gold']) for r in ret if r['arm']=='q16' and r['group']==h.GROUPS[0]]
    for group in h.GROUPS:
        def select(stage):return [r for r in cases if r['group']==group and r['split']==stage]
        p=panels[group]=dict(fit=select('fit'),val=select('val'))
        for rootpath,methods,others,file in [(sh,h.OO,cs.DEPLOYED,'fit.jsonl'),
                                       (qu,qr.TRAIN,qr.DEV,'fits.jsonl')]:
            records=[];develop=[]
            for a in methods:
                for r in p['fit']:
                    records.append(dict(group=group,id=r['id'],margin=2 if r['gold']=='YES' else -2,arm=a,split='fit'))
            for a in others:
                for r in p['val']:
                    m=0
                    if a in ('translation','equivalent','lora','fixed_one','rank_four','angles','placebo'):
                        m=int(r['pair']<9 and r['gold']=='YES')
                    elif a in ('integer','activation','coupling'):
                        m=int(r['pair']<11 and r['gold']=='YES')
                    develop.append(dict(group=group,id=r['id'],margin=m,arm=a,split='val'))
                for r in ret:
                    if r['arm']=='q16' and r['group']==group:
                        develop.append(dict(group=group,id=r['id'],margin=r['margin'],arm=a,split='keep'))
            lines(rootpath/'runs'/group/file,records)
            lines(rootpath/'runs'/group/'results.jsonl',develop)
    dump(du/'panels.json',panels)
    dump(du/'manifest.json',cases)
    dump(wh/'retain.json',keep)
    for t,v in [(du/'fits.jsonl',train),(du/'results.jsonl',base),(wh/'predictions.jsonl',signed),
                (wh/'retention.jsonl',ret)]:lines(t,v)
    dump(sh/'verdict.json',cs.calculate(sh/'runs',du,wh,cases,keep))
    dump(qu/'verdict.json',qr.compute(qu/'runs',du,wh,sh))

class Results(unittest.TestCase):
    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture(root)
            report=h.summary(root)
            self.assertFalse(report['proof_of_superiority'])
            for row in report['groups'].values():
                self.assertEqual(row['winning_choices'],list(h.PRIMARY))
                self.assertEqual(row['comparisons']['coupling']['all']['pair_lead'],2)
                self.assertEqual(row['comparisons']['walsh512']['applicable']['item_lead'],4)
            path=root/'query/runs/solo-S2/results.jsonl'
            lines(path,list(h.rows(path))[1:])
            with self.assertRaises(ValueError):h.summary(root)
    def test_label_free_panel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture(root)
            path=root/'duel/panels.json'
            source=h.read(path)
            first=h.summary(root)
            for p in source.values():
                p['val']=[{'id':v['id']} for v in reversed(p['val'])]
            dump(path,source)
            self.assertEqual(first,h.summary(root))
            pos=source[h.GROUPS[0]]['val'][0]
            pos['gold']='X'
            dump(path,source)
            with self.assertRaises(ValueError):h.read(path)
            del pos['gold']
            pos['id']='unmatched-id'
            dump(path,source)
            with self.assertRaises(ValueError):h.read(path)
    def test_zero_and_ties(self):
        a=h.grades([('a','b')],dict(a=0,b=0))
        self.assertEqual(a['right'],['b'])
        self.assertEqual((a['ordered'],a['complete_pairs']),(0,0))
        vals={'x':a,'lora':a,'lora_offset':a}
        fit={'lora':dict(ordered=24,bce=.1)}
        d=h.edge(vals,fit,'x',['lora'])
        self.assertEqual((d['items_needed'],d['pairs_needed']),(1,1))
        self.assertFalse(d['leads'])
        vals['x']=h.grades([('a','b')],dict(a=1,b=-1))
        fit['lora']['bce']=.35
        d=h.edge(vals,fit,'x',['lora'])
        self.assertTrue(d['leads'])
        self.assertFalse(d['beats_fitted_set'])

if __name__=='__main__':unittest.main()
