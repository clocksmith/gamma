"""Generated cases and old histograms. Never read model arrays in these tests."""
import unittest
import numpy as np
from partitions import CHOICES,verify_layout,pins
from measure_center import select
from judge_center import profiles,price,old,read
import coords

class Cells(unittest.TestCase):
    def test_all(self):
        for name in CHOICES:
            record=select(name)
            self.assertEqual(record['runs'],3840)
            self.assertEqual(record,pins(name))
            _,start,sizes,cast=verify_layout(name)
            a=np.arange(65536)
            lower=np.asarray(start)
            hi=lower+np.asarray(sizes)-1
            self.assertTrue(np.all((lower<=a)&(a<=hi)))
            self.assertTrue(np.all(lower[hi]==lower))
            self.assertTrue(np.all(np.asarray(cast)[lower]==np.asarray(cast)[hi]))
            self.assertTrue(np.all((lower>>10)==(hi>>10)))
            source=coords.ALPH.copy()[None,:]
            for shift in (0.,-0.,-.004,1.e-5,.03125):
                d=np.full(source.shape,shift,dtype='f8')
                y,n,stream=coords.ordered(source,d)
                back=coords.starting(y,d,n,stream)
                np.testing.assert_array_equal(back,source)
                z=lower[y].reshape(-1)
                _,m=np.unique(z,return_counts=True)
                total=1
                # A candidate list is required at *each* observed position.
                # A k-way collision occurs k times in this complete-alphabet test.
                for k in m:total*=int(k)**int(k)
                self.assertEqual(n,(total-1).bit_length())
                self.assertTrue(np.all(np.asarray(sizes)[lower[y]]==np.asarray(sizes)[y]))
        select('left')

    def test_prior_costs(self):
        curves=profiles()
        prior=read('../phase_groups/physical.json')['rows']
        authority=old.vectors()
        for r in prior:
            x=read('../phase_many/observed/s%02d.json'%r['mask'])
            got=price(x['histogram'],curves,authority)
            self.assertEqual((got['phase'],got['single'],got['oracle']),(r['phase'],r['single'],r['free']))
            self.assertEqual(got['witness'],r['profiles'])
        mid=[0]*171;mid[130]=1
        got=price(mid,curves,authority)
        self.assertEqual(got['phase'],22)
        self.assertEqual(got['oracle'],23)

if __name__=='__main__':unittest.main()
