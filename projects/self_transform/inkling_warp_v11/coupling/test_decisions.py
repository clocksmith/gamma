import unittest,copy
from test_signed import synthetic
import decision_check as c

class Verdict(unittest.TestCase):
    def setUp(self):
        examples,train,base,other,repeat=synthetic()
        self.g=g=c.d.GROUPS[0]
        pairs=c.d.index_manifest(examples)
        ft=c.d.index_logits(train,pairs,'fit')
        v=c.d.index_logits(base,pairs,'val')
        extra=c.w.index_extras(other,pairs)
        k,keep=c.w.index_retention(repeat)
        self.args=[g,k,pairs,ft,v,extra,k,keep]
        self.fit=[];self.dev=[]
        for split in ['fit','val','keep']:
            for a in c.FITTED if split=='fit' else c.DEPLOYED:
                if split=='keep':vals=keep[g,'q16']
                elif split=='fit':vals=ft[g,'plain_lora',25]
                elif a in ('replay','q16'):vals=v[g,'q16',None]
                elif a=='coupling':vals=extra[g,'walsh512','val']
                else:vals=v[g,'plain_lora',None]
                for uid,x in vals.items():
                    (self.fit if split=='fit' else self.dev).append(dict(group=g,split=split,id=uid,arm=a,margin=x))
    def run_case(self):return c.outcomes(*self.args,self.fit,self.dev)
    def test_known(self):
        ans=self.run_case()['comparisons']
        self.assertTrue(ans['coupling']['strict_coupling'])
        self.assertFalse(ans['translation']['local_edge'])
        self.assertFalse(ans['coupling']['signed_alternatives'])
    def test_tie(self):
        values={r['id']:r['margin'] for r in self.dev if r['arm']=='coupling' and r['split']=='val'}
        for r in self.dev:
            if r['arm']=='rank_four' and r['split']=='val':r['margin']=values[r['id']]
        self.assertFalse(self.run_case()['comparisons']['coupling']['local_edge'])
    def test_corrupt(self):
        original=copy.deepcopy(self.dev)
        for a in ('replay','q16','equivalent','coupling'):
            self.dev=copy.deepcopy(original)
            row=next(r for r in self.dev if r['arm']==a)
            row['margin']=float('nan') if a=='coupling' else row['margin']+1.
            with self.assertRaises(ValueError):self.run_case()
        self.dev=original[:-1]
        with self.assertRaises(ValueError):self.run_case()
        self.dev=original+[original[0]]
        with self.assertRaises(ValueError):self.run_case()
    def test_retention(self):
        next(r for r in self.dev if r['arm']=='coupling' and r['split']=='keep')['margin']=-20.
        row=self.run_case()['comparisons']['coupling']
        self.assertTrue(row['local_edge'])
        self.assertFalse(row['strict_coupling'])
