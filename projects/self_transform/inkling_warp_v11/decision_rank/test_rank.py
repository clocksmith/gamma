"""Exactness of both arithmetic paths and rejection of modified witnesses."""
import copy
from fractions import Fraction
from pathlib import Path
import sys
import json
import unittest

import numpy as np

import upper
import lower
import check_rank as audit

SRC=Path(sys.argv.pop(1)) if len(sys.argv)>1 else Path('../bithead')

class Test(unittest.TestCase):
    def test_zeros_and_extreme_dots(self):
        rng=np.random.default_rng(6703)
        h=rng.integers(0,2**32,(4,81),dtype=np.uint32)
        w=rng.integers(0,2**16,(3,81),dtype=np.uint16)
        h[0,:7]=[0,1,0x80000000,0x807fffff,0x00800000,0x7f7fffff,0xff7fffff]
        w[0,:7]=[0,1,0x8000,0x807f,0x0080,0x7f7f,0xff7f]
        h[((h>>23)&255)==255]=0
        w[((w>>7)&255)==255]=0
        f32=h.view('<f4')
        self.assertTrue(np.array_equal(upper.residues(f32),np.vectorize(audit.residue)(f32)))
        dots,e=lower.logits(f32,w)
        for i,x in enumerate(f32):
            for j,y in enumerate((w.astype('uint32')<<16).view('<f4')):
                exact=sum(Fraction(float(a))*Fraction(float(b)) for a,b in zip(x,y))
                self.assertEqual(exact,int(dots[i,j])*Fraction(2)**e)

    def test_cliques(self):
        a=np.asarray([[0,2,2],[2,0,2],[2,2,0]]*2)
        y=np.arange(6)%3
        self.assertEqual(len(lower.triples(a,y)),2)
        self.assertEqual(lower.triples(a*0,y),[])
        a[0,1]=a[3,1]=0
        self.assertEqual(lower.triples(a,y),[])

    def test_bad_triangles(self):
        one=dict(rows=[0,1,2],labels=[1,3,2],scores=[[0,2,2],[3,0,2],[1,1,0]])
        r=dict(source=audit.SOURCE,base=audit.BASE,units=-12,triples=[one],rank_ge_2=True,
               ntriples=1,upper_bound=511)
        y=bytes([1,3,2])
        self.assertEqual(audit.check_lower(y,r),1)
        d=copy.deepcopy(r)
        d['triples'].append(one)
        d.update(ntriples=2,upper_bound=510)
        with self.assertRaisesRegex(ValueError,'disjoint'):audit.check_lower(y,d)
        one['scores'][0][1]=0
        with self.assertRaisesRegex(ValueError,'strict'):audit.check_lower(y,r)

    def test_fitting(self):
        x,y=audit.fitting(SRC)
        meta=json.loads(Path('upper.json').read_text())
        inv=bytearray(Path('inverse.u16').read_bytes())
        self.assertGreater(audit.check_upper(x,y,meta,inv),0)
        inv[3]^=1
        meta['inverse_sha']=audit.sha(inv)
        with self.assertRaisesRegex(ValueError,'inverse'):audit.check_upper(x,y,meta,inv)
        with self.assertRaisesRegex(ValueError,'source'):audit.check_upper(x[::-1].copy(),y,meta,inv)

    def test_pivots(self):
        a=np.array([[0,0,1,1],[0,1,0,1],[0,2,2,1]],dtype='int64')
        cols,d,inv=upper.solve(a)
        self.assertEqual(cols,[1,2,3])
        self.assertEqual(d,audit.determinant(a[:,cols]))
        self.assertEqual(upper.solve(a[:,:3]),([1,2],None,None))

if __name__=='__main__': unittest.main()
