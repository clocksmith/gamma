import unittest,random,math
import numpy as np
from axes import *
from runtime import *
from experiment import execute

def toy(r,m,n,seed=911):
    rng=np.random.default_rng(seed)
    def pack(z):return ((z.astype('f4').view('u4')>>16).astype('<u2'))
    f=pack(rng.normal(0,.003,(r,n))),pack(rng.normal(0,.004,(m,r)))
    w=(rng.integers(14643,15360,size=(m,n),dtype='u4')<<16).view('f4').astype('f2').view('u2')
    return w,f

class Test(unittest.TestCase):
    def test_every_signed_element(self):
        for r in range(2,6):
            w,f=toy(r,6,7)
            f[0][0,0]=32768
            compile_rank(f)
            initial=core.sha(*f)
            mat=core.change(decoded(f),slice(0,len(w)))
            for k in ['perm','turn']:
                seen=set()
                for x in range(capacity(k,r)):
                    set_code(f,k,x)
                    seen.add(core.sha(*f))
                    self.assertEqual(read_code(f,k),x)
                    self.assertTrue(np.array_equal(core.change(decoded(f),slice(0,len(w))),mat))
                    set_code(f,k,x,True)
                    self.assertEqual(initial,core.sha(*f))
                self.assertEqual(len(seen),capacity(k,r))
    def test_scale(self):
        w,f=toy(2,7,6)
        scale(f,centers(f))
        initial=core.sha(*f)
        mat=core.change(decoded(f),slice(0,len(w)))
        seen=set()
        for x in range(32**2):
            set_code(f,'dyadic',x)
            self.assertEqual(read_code(f,'dyadic'),x)
            self.assertTrue(np.array_equal(core.change(decoded(f),slice(0,len(w))),mat))
            seen.add(core.sha(*f))
            set_code(f,'dyadic',x,True)
            self.assertEqual(core.sha(*f),initial)
        self.assertEqual(len(seen),1024)
    def test_reject(self):
        w,f=toy(5,17,3)
        compile_rank(f)
        change_sign(f,0)
        with self.assertRaises(ValueError):read_code(f,'turn')
        f[0][0]=f[0][1]
        with self.assertRaises(ValueError):compile_rank(f)
        f[0][0,1]=1
        with self.assertRaises(ValueError):centers(f)
        with self.assertRaises(ValueError):encode([(w,f)],'turn',0,capacity('turn',5)+1)
    def test_runtime(self):
        state=[toy(32,38,18,seed=i+44) for i in range(4)]
        for w,f in state:w.flat[:2]=[0,32768]
        records=[audit_site(*s) for s in state]
        self.assertTrue(all(d['hist'] and d['ordinary']==d['compiled'] for d in records))
        for k in ['external','perm','turn','dyadic']:
            z=execute(state,records,k)
            self.assertNotIn('rejected',z)
            self.assertEqual(z['initial'],z['restored'])
            self.assertEqual(z['ordinary_product']['disagree'],0)
            self.assertGreater(z['install']['side_bytes'],0) if k=='external' else self.assertEqual(z['install']['side_bytes'],0)
    def test_preflight(self):
        a=[toy(8,6,10,seed=i) for i in (85,96)]
        for w,f in a:w[0,0]=32768
        y=[audit_site(*s)['ordinary'] for s in a]
        old=stamp(a)
        with self.assertRaises(ValueError):write(a,old,[y[0],'0'*64],'turn')
        self.assertEqual(stamp(a),old)
        x,side,_=write(a,old,y,'external')
        for bad in [side+b'\0',side[:-1]]:
            with self.assertRaises(ValueError):write(a,x,[t for t,_ in old],'external',True,bad,[f for _,f in old])
            self.assertEqual(stamp(a),x)
        write(a,x,[t for t,_ in old],'external',True,side,[f for _,f in old])
        self.assertEqual(stamp(a),old)
    def test_ranks(self):
        rng=random.Random(410)
        for r in (8,16,32,64):
            _,f=toy(r,9,18)
            compile_rank(f)
            for proper in (False,True):
                k='turn' if proper else 'perm'
                for j in range(20):
                    cap=capacity(k,r)
                    q=(cap-1) if j==0 else rng.randrange(cap)
                    initial=core.sha(*f)
                    set_code(f,k,q)
                    self.assertEqual(read_code(f,k),q)
                    set_code(f,k,q,True)
                    self.assertEqual(initial,core.sha(*f))
if __name__=='__main__':unittest.main()
