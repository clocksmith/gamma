"""Exact alphabet, group recovery, finite trits, corrupted data and full transitions on generated sites."""
import unittest,hashlib,math
import numpy as np
import bank,cells as c,change as tr,library,codes
from coords import offsets,rank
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
            y,a,m,dig=offsets(w,d,False)
            real=(w.view('f2').astype('f8')+d).astype('f2').view('u2')
            np.testing.assert_array_equal(y,real)
            # Count every member across the entire known alphabet.
            u,v,n=np.unique(c.LO[real],return_index=True,return_counts=True)
            index=np.searchsorted(u,c.LO[real])
            np.testing.assert_array_equal(n[index],m)
            np.testing.assert_array_equal(v[index],a)
            np.testing.assert_array_equal(ALPH[a+dig],w)
            bits,raw=rank(m,dig)
            for z in [c.LO[y],c.LO[y]+c.LENGTH[y]-1]:
                np.testing.assert_array_equal(c.starting(z,d,bits,raw),w)

    def test_layout(self):
        q=generated(64,3072)
        d=np.random.default_rng(65021).normal(0,.000441,q.shape)
        y,n,raw=c.ordered(q,d)
        pos=c.coord(y)
        self.assertTrue(len(np.unique(pos))==pos.size)
        self.assertTrue(np.all(c.LENGTH[y.ravel()[pos[:,1]]]==3))
        for mode in codes.MODES:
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
        for mode in codes.MODES:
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

    def test_products(self):
        rng=np.random.default_rng(4008)
        for w in [16,1024,2304,3072]:
            group=[{0:(rng.standard_normal((128,r),dtype='f4'),rng.standard_normal((r,w),dtype='f4'))}
                   for r in (16,16,32)]
            for mask in range(1,8):
                h=(group,0,slice(64,128),w,mask)
                self.assertEqual(library.delta(*h).tobytes(),bank.delta(*h).tobytes())

    def test_choices(self):
        """Find closest legal representatives by direct enumeration on actual intervals."""
        rng=np.random.default_rng(5749)
        q=generated(16,3072)
        d=rng.normal(0,.00044,q.shape)
        y=c.ordered(q,d)[0]
        where=c.coord(y).copy()
        rng.shuffle(where)
        for mode in codes.MODES:
            k,phase,free=codes.shape(mode)
            target=np.arange(256,dtype='u1')
            z=y.copy()
            c.transform(z,where,mode,target,d,q)
            self.assertEqual(c.read(z,where,mode,len(target)),target.tobytes())
            dec=codes.tables(mode)[0]
            for j,t in enumerate(range(512 if k==3 else 256)):
                label=((t//2)>>(4*(t%2)))&15 if k==3 else t
                loc=where[j*k:(j+1)*k].ravel()
                x=y.ravel()[loc]
                deployed=z.ravel()[loc]
                ordinary=x.view('f2').astype('f8')
                actual=deployed.view('f2').astype('f8')
                truth=q.ravel()[loc].view('f2').astype('f8')+d.ravel()[loc]
                physical=np.square(actual-ordinary).sum()
                distance=np.count_nonzero(x!=deployed)
                coords=(x-c.LO[x]).reshape(k,2)
                costs=[]
                for dest in np.flatnonzero(dec==label):
                    bits=int(dest);count=0;squared=0
                    for i,(u,v) in enumerate(coords):
                        a,b=int(u),int(v)
                        digit=bits&3;bits>>=2
                        steps=[]
                        for r in range(int(c.LENGTH[x[i*2]])):
                            for s in range(3):
                                m,n=abs(r-a),abs(s-b)
                                if m>1 or n>1 or (not free and m+n>1):continue
                                code=([0,1,2,2,1,0,0,1,2][3*r+s] if phase else r%2+2*(s%2))
                                if code!=digit:continue
                                p=(c.LO[x[2*i:2*i+2]]+np.array([r,s],'u2')).view('f2').astype('f8')
                                steps.append((m+n,np.square(p-ordinary[2*i:2*i+2]).sum()))
                        if not steps:break
                        m,e=min(steps);count+=m;squared+=e
                    else:costs.append((count,squared))
                self.assertEqual((distance,physical),min(costs))
                for u0 in np.flatnonzero(x!=deployed):
                    if phase and u0%2:continue
                    y0=int(x[u0])
                    if y0==int(c.LO[y0])+1 and c.LENGTH[y0]==3:
                        options=np.array([y0-1,y0+1],'u2').view('f2').astype('f8')
                        self.assertEqual(abs(actual[u0]-truth[u0]),min(abs(options-truth[u0])))

if __name__=='__main__':unittest.main()
