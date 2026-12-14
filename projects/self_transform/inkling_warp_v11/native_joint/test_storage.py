"""Equal-input brute force, exhaustive cast, preflight, malformed state and export tests."""
import ctypes as c,itertools,math,unittest,subprocess,os
import numpy as np
import joint as j
import storage as st
from fit_paths import draw

def independent_table():
    w=np.arange(65536,dtype='<u2')
    with np.errstate(invalid='ignore'):
        x=w.view('f2').astype('f8')
        g=np.abs(x)
        fraction,power=np.frexp(g)
        units=np.rint(fraction*256).astype('i4')
        idx=(power+125)*128+units
        idx[g==0]=0
        y=(idx.astype('u2')|(w&32768))
    return y

def counts(x,k,v,g,h):
    r=0
    for i in reversed(range(h+1)):r=g*r+(((x//(g**i))+(k//(g**i))*v)%g)
    return r

def decode(code,gen,m,g,h):
    answer=[];s=0
    n=len(code)
    for i in range(m):
        a=i*n//m
        for q in range(a,(i+1)*n//m):s=counts(s,int(gen[8*(i%4)+(q-a)%8]),code[q],g,h)
        answer.append(s%g)
        s//=g
    return tuple(answer)

def example(s=(128,2304),seed=2409):
    rng=np.random.default_rng(seed)
    def bf(x):return (x.astype('<f4').view('u4')>>16).astype('<u2')
    sh=(s[0],s[1])
    x=bf(rng.normal(0,.02,sh))
    w=(x.astype('u4')<<16).view('f4').astype('f2').view('u2')
    w.flat[[9,24,1456]]=[0,32768,1]
    raw=j.factor_data((bf(rng.normal(0,.002,(32,s[1]))),bf(rng.normal(0,.002,(s[0],32)))))
    keys={k:draw(rng,*j.MODES[k]) for k in j.MODES}
    return w,raw,keys

class Checks(unittest.TestCase):
    def test_tables(self):
        t=independent_table()
        u=np.empty(65536,'u2')
        self.assertEqual(j.api.cast_grid(u.ctypes.data),0)
        finite=(np.arange(65536)&32767)<31744
        np.testing.assert_array_equal(t[finite],u[finite])
    def test_intervals(self):
        w=j.core.ALPH.copy()[None,:]
        for delta in (0.,-0.,1.3e-8,.0031,-.0029):
            d=np.full(w.shape,delta)
            y,f,m,dig=j.intervals(w,d,False)
            t=independent_table()
            st.check_sets(w,d,y,f,m,dig,t)
            z=y.copy();z[t[y]==t[y^1]]^=1
            _,low,counts,_=j.intervals(z,d,True)
            np.testing.assert_array_equal(f,low)
            np.testing.assert_array_equal(m,counts)
            idx=(m>1).ravel()
            a,b=j.rank(m.ravel()[idx],dig.ravel()[idx])
            np.testing.assert_array_equal(j.unrank(low.ravel()[idx],counts.ravel()[idx],a,b),w.ravel()[idx])
    def test_brute(self):
        for k,(g,r) in j.MODES.items():
            gen=draw(np.random.default_rng(916),g,r)
            h=round(math.log(r,g))
            n,m=(8,4) if g==2 else (5,3)
            y=(np.arange(n)%g).astype('u1')
            price=(np.arange(n)[::-1]%3).astype('u1')
            def cost(x):return sum(4**int(a)*min((int(b)-int(v))%g,(int(v)-int(b))%g)
                                   for a,b,v in zip(price,y,x,strict=True))
            truth={}
            for choices in itertools.product(range(g),repeat=n):
                target=decode(choices,gen,m,g,h)
                truth[target]=min(truth.get(target,math.inf),cost(choices))
            self.assertEqual(len(truth),g**m)
            for want,best in truth.items():
                ph=y.copy()
                d=np.array(want,'u1')
                j.solve(k,gen,ph,price,d,True)
                self.assertEqual(cost(ph),best)
                self.assertEqual(decode(ph.tolist(),gen,m,g,h),want)
                d[:]=0
                j.solve(k,gen,ph,price,d,False)
                self.assertEqual(d.tolist(),list(want))
    def test_plane(self):
        for i in range(1,15):
            x=np.array([i*1024,i*1024+32768],dtype='u2')
            corners=np.array([0,1,2,3],dtype='u1')
            a=np.tile(x,4)
            z=((a&65534)|j.from_corners(corners,a)).astype('u2')
            np.testing.assert_array_equal(j.corners(z),corners)
            pts=z.view('f2').astype('f8').reshape(4,2)
            pts=pts[:,0]+1j*pts[:,1]
            np.testing.assert_array_equal(pts.mean()+1j*(pts-pts.mean()),np.roll(pts,-1))
    def test_joint(self):
        s=(1024,2304)
        w,raw,conf=example(s)
        tab=independent_table()
        ref=st.audit(w,raw,2,tab,s)
        for arm in j.ARMS:
            info=st.install(w,raw,2,arm,conf,ref,tab,s)
            self.assertGreater(info['changes'],0)
            for i in [0,w.size-1]:
                w.flat[i]^=1
                altered=j.digest(w)
                with self.assertRaises(ValueError):st.restore(w,2,conf,s)
                self.assertEqual(j.digest(w),altered)
                w.flat[i]^=1
            back,v=st.restore(w,2,conf,s)
            self.assertEqual(back,raw)
            self.assertEqual(v['restored'],ref['initial'])
            self.assertEqual(v['active'],info['active'])
            self.assertEqual(v['arm'],arm)
    def test_corrupt(self):
        w,raw,conf=example((64,1024))
        tab=independent_table()
        ref=st.audit(w,raw,2,tab,w.shape)
        with self.assertRaises(ValueError):st.install(w,raw,2,'phase16',conf,ref,tab,w.shape)
        self.assertEqual(j.digest(w).hex(),ref['initial'])
        for z in (raw[:-1],raw+b'/',b''):
            with self.assertRaises(ValueError):j.expand(z,0,len(raw))
        with self.assertRaises(ValueError):j.unrank(np.array([1],dtype='u2'),np.array([3],dtype='u2'),2,b'\3')
        with self.assertRaises(ValueError):j.order(np.zeros(128,'u2'))
        with self.assertRaises(ValueError):j.solve('phase16',np.zeros(32,'u1'),np.ones(2,'u1'),
                                                  np.ones(2,'u1'),np.ones(1,'u1'),True)
if __name__=='__main__':unittest.main()
