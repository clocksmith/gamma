from pathlib import Path
import unittest
import numpy as np
from gram import cert,integers,prod,Q
import calibrate


class Certificate(unittest.TestCase):
    def test_integer_gram(self):
        w=np.random.default_rng(191).integers(13400,16110,(64,2304),dtype=np.uint16)
        w[::2,::2]|=32768
        x,d=integers(w.tolist())
        g=prod(x,x)
        assert not any(map(sum,g))
        c,_=calibrate.witness()
        y=c/16.-(w.astype('<u4')<<16).view('<f4').astype(np.float64)
        z=y-y.mean(0)
        self.assertTrue(np.allclose(np.array(g,dtype=float)/d,z@z.T,atol=1.e-12,rtol=1.e-12))

    def test_upper_lower(self):
        gram=[[int(i==j)*64-1 for i in range(64)] for j in range(64)]
        lam,vec=np.linalg.eigh(gram)
        row=dict(d=1,gram=gram,root='pin',values=[64*Q]*63+[0],
                 columns=np.rint(vec.T[::-1]*Q).astype('i8').tolist())
        source={'initial':'pin','exact':{'deviation_num':'299'}}
        for altered in [False,True]:
            if altered:
                row['columns'][4][2]+=Q//5
            result=cert(row,source)
            for rank,m in result['ranks'].items():
                exact=((63-int(rank))*64/567)**.5
                assert m['lower']<=exact<=m['upper']
        row['gram'][0][1]+=1
        with self.assertRaises(ValueError):
            cert(row,source)
