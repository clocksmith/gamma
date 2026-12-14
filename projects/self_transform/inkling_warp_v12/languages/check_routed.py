"""Reference checks for both expert layouts without requiring the checkpoint or public factor files."""
from pathlib import Path
import unittest,os
import torch as t
import full_lora as bl
from reader12 import shapes,read,EXPERTS


class Check(unittest.TestCase):
    def test_names(self):
        observed=read(Path('inventory.json').read_bytes())
        for k in observed:
            specs=list(shapes(k))
            self.assertEqual(len(specs),observed[k]['pairs'])
            self.assertEqual(len({a[1] for a in specs}),len(specs))
            self.assertEqual(len([x for x in specs if len(x[0])==2]),144)

    def test_layout(self):
        f=bl.kernel(os.environ['ROUTED'])
        rng=t.Generator().manual_seed(357)
        for slot,(_,x,y) in enumerate(EXPERTS.values()):
            a=t.randn(128,32,x,generator=rng)/x**.5
            b=t.randn(128,y,32,generator=rng)/32**.5
            variant=(a,b[:1]) if slot==2 else (a[:1],b)
            for pair in ((a,b),variant):
                r=bl.compare_slot(f,pair,slot,105+slot)
                self.assertLess(r['relative'],1e-4)
            ids=t.arange(8).view(1,8)
            ids[0,7]=128
            z=t.ones(8,2304)
            with self.assertRaises(ValueError):
                bl.add(f,slot,z,t.zeros(8 if slot==2 else 1,x),ids,(a,b))
            self.assertTrue(bool((z==1).all()))


if __name__=='__main__':unittest.main()
