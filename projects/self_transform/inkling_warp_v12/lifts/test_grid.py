from pathlib import Path
import hashlib, os, unittest
import numpy as np
from program12 import (Runtime,decode,encode,Step,sha,KINDS,OPTIONS,W,H,GRID,MASK,
                       enable,planes,anchors,CYCLE)
from scalar12 import reference,cycle

lib=os.environ['LIFT']


def step(seed,key,axis,mode,layout=0,scale=2):
    rng=np.random.default_rng(seed)
    n,m=OPTIONS[layout]
    u=rng.integers(-128,128,n,dtype='i1')
    f=rng.integers(-128,128,(m,5),dtype='i1')
    for j,on in enumerate(enable(mode)):
        if not on:f[:,j]=0
    return Step(key,axis,mode,scale,layout,u.tobytes(),f.tobytes())


def make(seed,key,n=2):
    rng=np.random.default_rng(seed)
    x=rng.integers(-900000,900001,(n,W)).astype('f')/np.float32(GRID)
    x[:,0:10]=[0.,-0.,1e-8,-1e-8,2.,-3.5,2**-23,2**-24,-2**-24,.125]
    x[0,10:16]=[2**-14,-2**-14,-.125,3*2**-14,.0625,-.0625]
    return x.T.copy() if key>31 else x


class Lift(unittest.TestCase):
    def test_layout(self):
        raw=Path(__file__).with_name('cycle.inc').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),CYCLE)
        self.assertEqual([int(v) for v in raw.split(b',') if v.strip()],cycle)
        for i in range(3):
            a,b=planes(i)
            self.assertTrue((a^b==MASK[i]).all())
            self.assertEqual(len(set(a.tolist()+b.tolist())),W)
        self.assertEqual(len(encode([step(8,k,1,3) for k in (11,17,23)])),492)
        self.assertEqual(len(encode([step(8,k,2,4,1) for k in (11,17,23)])),30012)

    def test_scalar(self):
        for n in range(120):
            key=(17 if n<60 else 49)
            mode=n%5;axis=(n//5)%3;layout=(n//15+n%3)%6
            op=step(n,key,axis,mode,layout,n%6)
            x=make(312+n,key,1)
            p=encode([op])
            self.assertEqual(decode(p),(op,))
            expected=x.copy()
            rt=Runtime({key:x},lib,mini=True)
            stat=rt.move([p])
            reference(expected,op,False)
            self.assertEqual(sha(x),sha(expected))
            self.assertGreater(stat['counts'][key][2],0)
            reference(expected,op,True)
            rt.move([])
            self.assertEqual(sha(x),sha(expected))
            self.assertEqual(rt.sha,rt.root)

    def test_overlap(self):
        x={i:make(17,i) for i in (11,17,49,23)}
        rt=Runtime(x,lib,mini=True)
        points=[encode([step(19*j+k,k,(j+k)%3,(j+2*k)%5,1) for k in x]) for j in range(3)]
        a,b,c=points
        roots={}
        for goal in [(b,c),(b,),(a,b,c),(b,c),(b,),(),(a,b),(b,a),(a,b),()]:
            rec=rt.move(goal)
            self.assertEqual(roots.setdefault(goal,rt.sha),rt.sha)
            if len(goal)==2 and rec['source_count']==3:self.assertEqual(rec['steps'],5*len(x))
        self.assertNotEqual(roots[a,b],roots[b,a])
        self.assertEqual(rt.sha,rt.root)

    def test_bad_commit(self):
        bad=Step(17,0,0,0,0,bytes([1]*24),bytes([0,0,0,1,1]*24))
        arrays={11:make(5,11),17:make(6,17)}
        x=arrays[17];x[-1,-2:]=np.float32((2**24-1)/GRID)
        rt=Runtime(arrays,lib,mini=True)
        target=encode([step(3,11,0,3),bad])
        with self.assertRaises(OverflowError):rt.move([target])
        self.assertEqual(anchors(arrays),rt.root)
        self.assertEqual(rt.active,())
        # A bad intermediate must be rejected even if the final requested sum would fit.
        cancel=Step(17,0,0,0,0,bytes([255]*24),bad.factors)
        with self.assertRaises(OverflowError):rt.move([target,encode([cancel])])
        self.assertEqual(anchors(arrays),rt.root)
        x[-1,-2]=np.nan
        rt=Runtime(arrays,lib,mini=True)
        with self.assertRaises(OverflowError):rt.move([target])
        self.assertEqual(anchors(arrays),rt.root)

    def test_malformed(self):
        op=step(23,17,1,1)
        data=encode([op])
        def patch(i,k):
            raw=data[:i]+bytes([k])+data[i+1:-32]
            return raw+sha(raw)
        for p in [data+b'x',data[:-1],patch(20+24+1,1),patch(16,24),patch(17,3),
                  patch(17,32),patch(18,6),patch(19,9),patch(0,0),patch(8,0)]:
            with self.assertRaises(ValueError):decode(p)
        with self.assertRaises(ValueError):encode([op,op])
        x=make(42,17)
        with self.assertRaises(ValueError):Runtime({17:x,12:x},lib,mini=True)
        rt=Runtime({17:x},lib,mini=True)
        with self.assertRaises(ValueError):rt.move([data,data])
        x[0,18]=.1
        with self.assertRaises(ValueError):rt.move([data])


if __name__=='__main__':unittest.main()
