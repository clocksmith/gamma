import unittest
from qualify import evidence
import independent

class Test(unittest.TestCase):
    def rows(self,mode):
        data={}
        fits=[]
        events=[]
        for t in independent.TASKS:
            rows=[]
            data[t]=rows
            events.append({'event':'init','task':t,'arm':'continued','sha':'x'})
            for j in range(8):
                uid='train-'+t+'-'+str(j)
                rows.append(dict(pair=j//2,flags='a',id=uid,matches=[[t,0]],gold='YES' if j%2 else 'NO'))
                for a in independent.ARMS:
                    for step in independent.STEPS:
                        shift=2. if mode=='shared' and step==0 else 0.
                        gap=2. if mode=='gap' and step else 0.
                        fits.append(dict(arm=a,id=uid,step=step,margin=shift+(gap if j%2 else -gap)))
        return data,fits,events
    def test_conditions(self):
        for mode in ('shared','gap','unchanged'):
            result=evidence(*self.rows(mode))
            self.assertEqual(result['eligible'],mode=='shared')
    def test_start_required(self):
        a,b,c=self.rows('shared')
        for wrong in (c[:-1],c+c):
            with self.assertRaises(ValueError):evidence(a,b,wrong)
        with self.assertRaises(ValueError):evidence(a,b[:-1],c)
if __name__=='__main__':unittest.main()
