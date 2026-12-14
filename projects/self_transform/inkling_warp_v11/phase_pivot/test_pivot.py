"""Small generated factors. No measured projections, held-out labels or adapter I/O."""
import math,unittest
from pathlib import Path
import numpy as np

import solver as fit
from pt_code import load_table


class Unit(unittest.TestCase):
    def test_constant(self):
        import pt_packet as pt,budget_map as bm
        for site in (8,14,20):
            for h in [pt.header(site,'0'*64,'free',1),bm.header(site,'0'*64,8,4)]:
                self.assertEqual(h[4],site)
        with self.assertRaises(ValueError):pt.header(11,'0'*64,'free',1)

    def test_maps(self):
        rng=np.random.default_rng(78)
        for _ in range(20):
            x,y=fit.balance(rng.normal(size=(19,2)),rng.normal(size=(2,14)))
            for name in ('phase','random','shear','general'):
                report=dict(checked=0,max_relative=0.)
                choices=fit.alternatives(x,y,x,y,name,'unit',report)
                self.assertEqual(report['checked'],2)
                for a,b in choices:
                    np.testing.assert_allclose(a@b,x@y,atol=1.e-12)
                if name=='phase':
                    def f(p,q):
                        return (p**4).sum()/fit.energy(p)**2+(q**4).sum()/fit.energy(q)**2
                    low,high=f(*choices[2]),f(*choices[1])
                    for angle in np.arange(0,math.pi,0.04):
                        c,s=math.cos(angle),math.sin(angle)
                        u=np.array([[c,-s],[s,c]])
                        a=f(x@u,u.T@y)
                        self.assertTrue(low-1.e-13<=a<=high+1.e-13)

    def test_matched(self):
        book=load_table(Path('../phase_path/learned/free.bin').read_bytes(),'free')
        g=np.random.default_rng(974)
        x=g.normal(size=(32,3));y=g.normal(size=(3,32))
        start=[(fit.path.fit(x[:,i],i+1,book),fit.path.fit(y[i],i+1,book)) for i in range(3)]
        for name in fit.METHODS:
            a,b=fit.controls.factors(start)
            terms=start[:]
            s=dict(calls=[0]*6,checked=0,max_relative=0.,fallback=0,one=[0]*4,pair=[0]*4)
            before=fit.fit_error(x,y,a,b)
            if name!='continue':
                fit.apply_two(x,y,a,b,[2,0],terms,book,name,'gen',s)
            else:
                for j in (2,0):terms[j]=fit.apply_one(x,y,a,b,j,terms[j],book,s)
            terms[1]=fit.apply_one(x,y,a,b,1,terms[1],book,s)
            self.assertEqual(s['calls'],[6,6,6,0,0,0])
            self.assertLessEqual(fit.fit_error(x,y,a,b),before)
            ca,cb=fit.controls.factors(terms)
            self.assertTrue(np.array_equal(ca,a) and np.array_equal(cb,b))


if __name__=='__main__':unittest.main()
