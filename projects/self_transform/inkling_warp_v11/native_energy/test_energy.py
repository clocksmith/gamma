import unittest,math,itertools,random
import numpy as np
from collections import defaultdict
from choices import need,Capacity,bins
from energy import turn,KINDS,Counting,profiles,partition
from observations import installed,observation
import native
import count_again as independent

def possible(w,free,k):
    select=set(np.flatnonzero(free).tolist())
    pool=[]
    if k=='disjoint':
        # Construct matching by encounter order without using the encoder.
        low=defaultdict(list)
        high=defaultdict(list)
        for j,x in enumerate(w.tolist()):
            if j in select:(high if x&1 else low)[x>>1].append(j)
        coin=[tuple(sorted(z)) for name,v in low.items() for z in zip(v,high[name])]
        match={x:y for x,y in coin}
        match.update({y:x for x,y in coin})
    for m in range(1<<len(w)):
        bits={i for i in range(len(w)) if m>>i&1}
        if not bits<=select:continue
        if k=='disjoint' and any(match.get(i) not in bits for i in bits):continue
        changed=w.copy()
        changed[list(bits)]^=1
        if k!='bit' and sorted(changed.tolist())!=sorted(w.tolist()):continue
        distance=np.linalg.norm(w.view('f2').astype('f8')-changed.view('f2').astype('f8'))**2
        unit=2**(48 if k=='bit' else 47)
        pool.append((round(distance*unit),tuple(sorted(bits))))
    return sorted(pool)

class TestEnergy(unittest.TestCase):
    def test_exhaust(self):
        rng=random.Random(3912702)
        trials=[[0,1,0,1,2048,2049,1024,1025,0x8000,0x8001],
                [1026,1026,1027,1027,2048,2049,2048,2049,3072,3073],
                [0,0,1,1,1,2,3,3,3,3],[0x8001,0x8000,1,1,2,3,0]]
        trials+=[[rng.choice([0,1,2,3,4096,4097,2048,2049,32768,32769]) for _ in range(8)] for _ in range(15)]
        for i,v in enumerate(trials):
            w=np.array(v,dtype='<u2')
            free=np.array([int(i<4 or rng.random()>.15) for _ in w],dtype='u1')
            for k in KINDS:
                truth=possible(w,free,k)
                K=len(truth)
                encoded=[]
                for r in range(K):
                    t,flips=turn(w,free,K,r,k)
                    self.assertEqual(t,truth[-1][0])
                    cost=sum(4**max(0,((int(w[x])&32767)>>10)-1) for x in flips)//(1 if k=='bit' else 2)
                    self.assertEqual(cost,truth[r][0])
                    encoded.append((cost,tuple(sorted(flips.tolist()))))
                    self.assertEqual(turn(w,free,K,list(reversed(flips.tolist())),k),(t,r))
                self.assertEqual(sorted(encoded),truth)
                with self.assertRaises(Capacity):turn(w,free,K+1,0,k)
                target=1+rng.randrange(K)
                self.assertEqual(turn(w,free,target,target-1,k)[0],truth[target-1][0])
                if target<K:
                    with self.assertRaises(ValueError):turn(w,free,target,list(encoded[target][1]),k)
                if k!='bit':
                    grouping=profiles(partition(w,free)[1])
                    v=[[e,a,b,n] for e,d in grouping.items() for (a,b),n in d.items()]
                    for c in set(x for x,y in truth):
                        hi,lo=independent.threshold(v,2*c,k=='disjoint')
                        self.assertEqual((hi,lo),(sum(x<=c for x,y in truth),sum(x<c for x,y in truth)))
    def test_large(self):
        rng=np.random.default_rng(13)
        for n in (2304,3072):
            w=(rng.integers(0,10,size=n)*1024+rng.integers(0,12,size=n)).astype('<u2')
            free=rng.random(n)>.08
            K=2**103+37
            for k in KINDS:
                for r in [0,1,2**27+1,K//2,K-1]:
                    t,flips=turn(w,free,K,r,k)
                    self.assertEqual(turn(w,free,K,flips.tolist(),k),(t,r))
    def test_real_arithmetic(self):
        rng=np.random.default_rng(53)
        w=(rng.integers(14900,15300,size=(3,2304),dtype='u4')<<16).view('f4').astype('f2').view('u2')
        a=np.ones((len(w),1),dtype='f4')
        b=rng.normal(0,.0002,(1,w.shape[1])).astype('f4')
        for z in (a,b):z.flags.writeable=False
        f=a,b
        start=native.sha(w)
        with installed():
            obs=observation(w,f)
            for v in obs['certificates']:independent.verify_profile(v)
            for k,v in obs['arms'].items():
                self.assertNotIn('rejected',v)
                side,_=native.move(w,f,native.sha(*f),k,start,v['sha'])
                native.move(w,f,native.sha(*f),k,v['sha'],start,True,side)
                self.assertEqual(native.sha(w),start)
        self.assertNotIn('exchange',native.METHODS)
    def test_invalid(self):
        w=np.array([0,0,1,1,1024,1025],dtype='u2')
        free=np.ones(len(w),'u1')
        for x in [[0],[0,3,4,5,5,5],[0,1],[1,5],[-1,4]]:
            with self.assertRaises(ValueError):turn(w,free,4,x,'exchange')
        with self.assertRaises(ValueError):turn(w,free,4,[1,2],'disjoint')
        with self.assertRaises(ValueError):turn(w,free,3,3,'exchange')

if __name__=='__main__':unittest.main()
