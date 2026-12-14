import numpy as np
import unittest
from learn import paths,Draw,random_key
from reference import NAMES,forward,extract,exhaustive

class TestPaths(unittest.TestCase):
    def test_short(self):
        for name in NAMES:
            for count in (16,64):
                rng=Draw('fixture/'+name+str(count))
                key=random_key(rng,name,count)
                for m,n in ((1,2),(1,3),(2,4),(2,5),(3,6)):
                    start=bytes([0x20,0x21,0x76,0x73,0x31,0x70][:n])
                    for i in range(4):
                        target=bytes((i+j)%4 for j in range(m))
                        coords=np.frombuffer(start,dtype='u1').copy()
                        values=np.frombuffer(target,dtype='u1')
                        meta=np.array([[0,n,0,m]],dtype='u4')
                        test=(name,count,key,meta,coords,values)
                        expected=exhaustive(start,target,key,name,count)
                        self.assertEqual(paths(*test,write=False).item(),expected,(name,count,m,n,i,key.hex()))
                        self.assertEqual(start,coords.tobytes())
                        self.assertEqual(paths(*test).item(),expected)
                        self.assertEqual(paths(*test,read=True).tobytes(),target)
                        self.assertEqual(extract(coords,m,key,name,count),list(target))
    def test_all_starts_have_all_actions(self):
        for name in NAMES:
            key=random_key(Draw('bound'),name,16)
            for i in range(8):
                for x in range(4):
                    for y in range(4):
                        for s in (0,1,2,3):
                            reachable={forward(s,key[6*i:6*i+6],name,[x+u,y+v,3],16)[0]
                                       for u in (0,1) for v in (0,1)}
                            self.assertEqual(reachable,set(range(4)))
    def test_damaged(self):
        p=np.array([[0,2,0,1]],dtype='u4')
        data=np.array([1],dtype='u1')
        words=np.array([0x21,0x21],dtype='u1')
        k=random_key(Draw('reject'),'phase',16)
        for kind in ('key','word','offset','step','phase'):
            q=p.copy();b=data.copy();v=words.copy();key=k
            if kind=='key':key=bytes(48)
            if kind=='word':v[1]=0x22
            if kind=='offset':q[0,0]=1
            if kind=='step':q[0,3]=0
            if kind=='phase':b[0]=4
            with self.assertRaises(ValueError):
                paths('phase',16,key,q,v,b)
if __name__=='__main__':unittest.main()
