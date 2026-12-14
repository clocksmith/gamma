"""Exact alphabet, group recovery, finite trits, corrupted data and full transitions on generated sites."""
import unittest,hashlib,math
import numpy as np
import bank,coords as c,transition as tr
from native import ALPH
from color import test as colors

def generated(h=64,w=1024,seed=4877):
    rng=np.random.default_rng(seed)
    first=(rng.normal(0,.023,(h,w)).astype('<f4').view('u4')>>16).astype('u4')
    view=(first<<16).view('f4').astype('f2').view('u2')
    view[0,:4]=[0,32768,4,32768+8]
    return view

def bf16():
    # Compute all finite cast magnitudes by an independent integer significand.
    w=np.arange(65536,dtype='u2')
    finite=(w&32767)<31744
    v=w[finite]
    f,p=np.frexp(abs(v.view('f2').astype('f8')))
    z=((p+125)*128+np.rint(256*f).astype('i4'))
    z[f==0]=0
    return finite,z.astype('u2')|(v&32768)

class Checks(unittest.TestCase):
    def test_alphabet(self):
        mask,truth=bf16()
        np.testing.assert_array_equal(c.CAST[mask],truth)
        self.assertEqual(len(ALPH),8704)
        for i in np.flatnonzero(mask):
            a=int(c.LO[i]);n=int(c.LENGTH[i])
            self.assertTrue(1<=n<=3 and a<=i<a+n and
                c.LO[a+n-1]==a and c.CAST[a]==c.CAST[i]==c.CAST[a+n-1]
                and (a>>10)==(i>>10)==((a+n-1)>>10))
        self.assertEqual(colors(2)['labels'][1]['full'],6)
        self.assertEqual(colors(3)['labels'][1]['full'],12)

    def test_intervals(self):
        w=ALPH.copy()[None,:]
        for r in [0.,-0.,-1.e-8,.0008544921875,-.004,.03125,1.]:
            d=np.full(w.shape,r,dtype='f8')
            y,a,m,dig=c.offsets(w,d,False)
            real=(w.view('f2').astype('f8')+d).astype('f2').view('u2')
            np.testing.assert_array_equal(y,real)
            # Count every member across the entire known alphabet.
            u,v,n=np.unique(c.LO[real],return_index=True,return_counts=True)
            index=np.searchsorted(u,c.LO[real])
            np.testing.assert_array_equal(n[index],m)
            np.testing.assert_array_equal(v[index],a)
            np.testing.assert_array_equal(ALPH[a+dig],w)
            bits,raw=c.rank(m,dig)
            for z in [c.LO[y],c.LO[y]+c.LENGTH[y]-1]:
                np.testing.assert_array_equal(c.starting(z,d,bits,raw),w)

    def test_packing(self):
        pr=np.random.default_rng(991309)
        for length in [0,1,2,14,18,19,38,1000,4096]:
            stream=pr.bytes(length)
            for m in [1,2,3]:
                y=c.labels(stream,m)
                self.assertEqual(len(y),c.slots(length,m))
                self.assertEqual(c.unpack(y,m,length),stream)
        with self.assertRaises(ValueError):c.unpack(np.full(96,2,'u1'),3,19)
        for n in [255,258,3000]:
            data=pr.bytes(n)
            for width in [2,4]:
                q=data[:n-n%width]
                method,a,b=bank.compress(q,width)
                self.assertEqual(q,bank.expand(a,method,len(q),width))
                self.assertEqual(len(a),min(t['size'] for t in b))
                for code in range(5):
                    x=bank.planes(q,width) if code in [2,4] else q
                    z=q if code==0 else bank.zlib.compress(x) if code<3 else bank.lzma.compress(x,preset=3)
                    self.assertEqual(q,bank.expand(z,code,len(q),width))
                    with self.assertRaises(ValueError):bank.expand(z+b'!',code,len(q),width)

    def test_layout(self):
        q=generated(64,3072)
        d=np.random.default_rng(65021).normal(0,.000441,q.shape)
        y,n,raw=c.ordered(q,d)
        pos=c.coord(y)
        self.assertTrue(len(np.unique(pos))==pos.size)
        self.assertTrue(np.all(c.LENGTH[y.ravel()[pos[:,1]]]==3))
        for mode in [1,2,3]:
            size=c.room(len(pos),mode)-len(raw)
            data=np.random.default_rng(99).bytes(size)
            z,r=c.install(y,q,d,0,0,mode,7,data,c.digest(data),0,len(data),n,raw,True)
            self.assertEqual(r['spare'],0)
            np.testing.assert_array_equal(pos,c.coord(z))
            flags,cursor,buf,(bits,code,start)=c.extract(z,0,0,mode)
            self.assertEqual((flags,cursor,buf,bits,code,start),((7,size,c.digest(data)),0,data,n,raw,c.digest(q)))
            np.testing.assert_array_equal(c.starting(z,d,bits,code),q)
            with self.assertRaises(ValueError):c.extract(z,1,0,mode)
            with self.assertRaises(ValueError):
                c.install(y,q,d,0,0,mode,7,data+b'!',c.digest(data),0,len(data)+1,n,raw,True)

    def test_stack(self):
        rng=np.random.default_rng(2655)
        w=[generated(seed=560),generated(128,2048,seed=219)]
        matrices=[[rng.normal(0,2.e-4,a.shape) for _ in range(3)] for a in w]
        stream=rng.bytes(1390)
        def parse(buf):
            self.assertEqual(stream,buf)
            return matrices,['fixed']
        def delta(group,i,sl,width,mask):
            return sum(q[sl] for j,q in enumerate(group[i]) if mask&(1<<j))
        first=tr.pin(w)
        for mode in [3,2,1]:
            context=[stream]
            old=0;state=first;seen={}
            for mask in (1,3,7,6,4,0,6,2,5,0):
                state,context,receipt=tr.change(w,mode,old,mask,state,first,['fixed'],context or None,
                                        True,parse,delta)
                self.assertEqual(state,seen.setdefault(mask,state))
                self.assertEqual(state,tr.pin(w))
                self.assertEqual(context,[] if mask else [stream])
                old=mask
                if mask==7:
                    w[1].flat[-1]^=1
                    altered=tr.pin(w)
                    with self.assertRaises(ValueError):
                        tr.change(w,mode,7,6,state,first,['fixed'],None,True,parse,delta)
                    self.assertEqual(altered,tr.pin(w))
                    w[1].flat[-1]^=1
                    with self.assertRaises(ValueError):
                        tr.change(w,mode,7,6,state,first[:-1]+['0'*64],['fixed'],None,True,parse,delta)
                    self.assertEqual(state,tr.pin(w))
            self.assertEqual(state,first)

if __name__=='__main__':unittest.main()
