import unittest
import torch as t
import compact as c


def start():
    r=t.Generator().manual_seed(526)
    return {i:(t.randn(2304,4,generator=r)/48,t.arange(4,0,-1.),
               t.randn(4,3072,generator=r)/55,.1) for i in c.bp.SITES}


class Tests(unittest.TestCase):
    def test_codec(self):
        for seeded in (False,True):
            z=c.Compact(start(),seeded)
            self.assertEqual(z.compare()['size'],4092)
            self.assertEqual(z.compare()['expanded'],64512)
            self.assertEqual(z.compare()['mask_bytes'],98304 if seeded else 0)
            blob=z.packet()
            with self.assertRaises(ValueError):c.unpack(blob[:-1])
            corrupted=blob[:16]+b'\0\0'+blob[18:-32]
            with self.assertRaises(ValueError):c.unpack(corrupted+c.sha(corrupted))
            y=c.unpack(blob)
            for k,p in y.items():
                self.assertEqual(tuple(s.shape for s in p),c.SHAPES)
                if not seeded:self.assertEqual([s.unique().numel() for s in p],[4,4])

    def test_transform(self):
        x=t.linspace(-1.,3.,4096)
        self.assertTrue(t.allclose(c.transform(c.transform(x)),x,atol=3.e-6))
        mask=c.sign(17,1)
        self.assertEqual(set(mask.tolist()),{-1.,1.})
        self.assertFalse(t.equal(mask,c.sign(11,1)))
        v=t.randn(672,generator=t.Generator().manual_seed(4))
        y=c.regenerate(v,mask,(1,3072))
        for i in [0,217,1171,3071]:
            truth=sum(float(x)*(-1)**((i&j).bit_count()) for j,x in enumerate(v))/64
            self.assertAlmostEqual(float(y[0,i]*mask[i]),truth,places=5)

    def test_steps(self):
        for seeded in (False,True):
            z=c.Compact(start(),seeded)
            pre=z.packet()
            for _ in range(2):
                z.opt.zero_grad(set_to_none=True)
                v=z.current()
                loss=sum(((a.sum()+1.0)**2)*((b.sum()+2.0)**2) for a,b in v.values())
                loss.backward()
                self.assertTrue(all(t.isfinite(x.grad).all() and x.grad.norm()>0 for q in z.param.values() for x in q))
                z.opt.step()
            self.assertNotEqual(pre,z.packet())
            z.compare()


if __name__=='__main__':unittest.main()
