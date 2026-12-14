"""Independent scalar oracle, forward agreement, inverse, domain, and training checks."""
from __future__ import annotations
import os,unittest,hashlib,math
import numpy as np
import torch as t
import group_fit as fit
import group_ops as op
import scalar12 as ref
from gqa import check,paired


def sample(rows):
    rng=np.random.default_rng(516)
    x={k:rng.integers(-900000,900001,(rows,3072),dtype=np.int32).astype(np.float32)/(2.0**23)
       for k in op.SITES}
    for v in x.values():
        v[0,:5]=[-0.,0.,2.,1e-11,-2.]
    return x


def program(axis,mode,seed):
    rng=t.Generator().manual_seed(seed)
    start={i:(t.randn((2304,1),generator=rng),0,0,0) for i in op.SITES}
    learner=fit.Learner(start,axis,mode)
    for y in learner.param.values():y.normal_(0.,33.,generator=rng)
    return learner


def direct(a,s):
    # Decode signs independently. Do not use any native row or band unpacker.
    for i,row in enumerate(a):
        sign=-1 if s.rows[i//8]&(1<<(i%8)) else 1
        gain=sign*s.rows[288+i//24]*2**s.shift
        for g in range(8):
            for j in range(128):
                x=384*g+j
                y=384*(g^s.axis)+128+j
                ix=5*(24*g+(j*3)//16)
                v=np.frombuffer(s.factors,'i1',5,ix)
                row[x],row[y]=ref.pair(row[x],row[y],v,gain,s.mode,False)


def root(x):
    return tuple(hashlib.sha256(memoryview(a).cast('B')).hexdigest() for a in x.values())


class Tests(unittest.TestCase):
    def setUp(self):
        self.x=sample(3)
        self.r=op.Runtime(self.x,os.environ['LIFT'],mini=True)

    def test_coverage(self):
        self.assertEqual(check(),(1024,1024))
        for axis in range(2):
            for d,(x,y) in enumerate(paired(bool(axis))):
                self.assertEqual((x//384,y//384),(d//128,(d//128)^axis))
                self.assertEqual((x%384,y%384),(d%128,128+d%128))

    def test_reference(self):
        init=root(self.x)
        for axis in range(2):
            for family in range(5):
                model=program(axis,family,930+10*axis+family)
                blob=model.packet()
                self.assertEqual(len(blob),4092)
                self.assertEqual(op.encode(op.decode(blob)),blob)
                model.compare(self.r)
                want=sample(3)
                for s in op.decode(blob):direct(want[s.site],s)
                self.r.move([blob])
                self.assertEqual(root(self.x),root(want))
                self.r.move([])
                self.assertEqual(root(self.x),init)

    def test_translation_and_term_masks(self):
        for axis in (0,1):
            both=program(axis,3,481)
            for mode in range(3):
                self.assertEqual(program(axis,mode,481).packet(),op.ablate(both.packet(),mode))

    def test_composition(self):
        a,b,c=[program(i%2,3,741+i).packet() for i in range(3)]
        r=self.r
        init=root(self.x)
        target=r.move([b,c])['states']
        r.move([])
        r.move([a])
        r.move([a,b])
        joint=r.move([a,b,c])
        after=r.move([b,c])
        self.assertNotEqual(joint['states'],after['states'])
        self.assertEqual(after['states'],target)
        self.assertEqual(after['steps'],3*5)
        r.move([c])
        r.move([])
        self.assertEqual(init,root(self.x))

    def test_corrupt(self):
        blob=program(1,3,211).packet()
        def change(pos,value):
            b=bytearray(blob[:-32]);b[pos]=value
            return bytes(b)+op.sha(b)
        initial=root(self.x)
        for invalid in [[blob[:-7]],[blob,blob],[blob[:-1]+bytes([blob[-1]^1])],
                        [change(17,2)],[change(18,5)],[change(16,17)],[change(19,6)],
                        [change(308,128)],[change(18,0)]]:
            with self.assertRaises(ValueError):self.r.move(invalid)
            self.assertEqual(root(self.x),initial)

    def test_overflow(self):
        q=sample(3)
        q[23][-1,7]=np.float32(2-2**-23)
        steps=[op.Step(i,0,0,0,b'\0'*288+bytes([1])*96,bytes([0,0,0,1,0])*192) for i in op.SITES]
        blob=op.encode(steps)
        r=op.Runtime(q,os.environ['LIFT'],True)
        init=root(q)
        # Two individually inverse steps cannot conceal an intermediate overflow.
        with self.assertRaises(OverflowError):r.move([blob,program(0,0,755).packet()])
        self.assertEqual(init,root(q))
        self.assertEqual(r.active,())
        with self.assertRaises(OverflowError):r.move([blob])
        self.assertEqual(init,root(q))
        q[11][0,2]=np.nan
        r=op.Runtime(q,os.environ['LIFT'],True)
        init=root(q)
        with self.assertRaises(OverflowError):r.move([blob])
        self.assertEqual(init,root(q))

    def test_gradient(self):
        rng=t.Generator().manual_seed(445)
        for axis in (0,1):
            for family in range(5):
                f=fit.Spec(17,axis,family)
                x=t.from_numpy(self.x[17])
                cot=t.randn(x.shape,generator=rng)
                z=t.randn((fit.N,),dtype=t.float64,generator=rng)*15
                direction=t.randn(z.shape,dtype=t.float64,generator=rng)
                v,d,_=f.pull(x,cot,z,discrete=False)
                def at(e):return f.pull(x,cot,z+e*direction,discrete=False)[0]
                fd=(at(1.e-4)-at(-1.e-4))/2.e-4
                self.assertTrue(math.isclose(fd,float(d@direction),abs_tol=1.e-8,rel_tol=1.e-6))
                actual=f.pull(x,cot,z)[1]
                self.assertGreater(float(actual.norm()),0.)
                for j,on in enumerate(op.enable(family)):
                    self.assertEqual(float(actual[2304+j::5].norm())>0,on)


if __name__=='__main__':unittest.main()
