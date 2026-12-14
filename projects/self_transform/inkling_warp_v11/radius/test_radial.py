"""Tests including a scalar independent check of the integer bounds."""
import hashlib,math,random,unittest
from fractions import Fraction as F
import numpy as np
import radial as r

def oracle(q,p,scale):
    # Deliberately scalar, use no eigenvectors, no numpy square roots and no fit code.
    c=1024
    out={k:F() for k in ('target','ideal','upper','lift','q14','four','gain','rounded_gain')}
    for x,y,s in zip(q.tolist(),p.tolist(),scale[:,0].tolist(),strict=True):
        weight=F(s)**2/c**2
        out['target']+=weight*c*c*sum((a-b)**2 for a,b in zip(x,y,strict=True))
        for j in range(0,len(x),128):
            lower=energy=upper=free=0
            for k in range(j,j+128,2):
                norm=lambda t:c**2*(t[k]**2+t[k+1]**2)
                energy+=norm(x)
                a,b=map(math.isqrt,(norm(x),norm(y)))
                z=b-a
                out['upper']+=weight*(abs(z)+1)**2
                for tag,error in [('ideal',0),('lift',1792),('q14',3200),('four',12800)]:
                    out[tag]+=weight*max(0,abs(z)-1-error)**2
                lower+=max(0,abs(z)-1)**2
                upper+=a*z
                free+=a+abs(z)+1
            deduction=math.ceil(F((abs(upper)+free)**2,energy)) if energy else 0
            gain=max(0,lower-deduction)
            out['gain']+=weight*gain
            out['rounded_gain']+=weight*max(0,math.isqrt(gain)-5793)**2
    return out

class Test(unittest.TestCase):
    def test_scalar(self):
        rng=np.random.default_rng(237)
        q=rng.integers(-32768,32768,(71,256),dtype=np.int16)
        p=rng.integers(-32768,32768,q.shape,dtype=np.int16)
        q[0]=0
        q[1]=-32768
        p[1]=32767
        q[2]=p[2]=0
        q[3,::2]=p[3,::2]=0
        scales=(rng.integers(1,257,(len(q),1))*2.**-23).astype('f')
        result=r.full(q,p,scales)
        D=1<<result['bits']
        for key,v in oracle(q,p,scales).items():
            self.assertEqual(result[key],v*D)
    def test_perfect_gain(self):
        q=np.arange(-64,64,dtype=np.int16).reshape(1,128)
        p=3*q.reshape(-1,2)[:,::-1].copy()
        p[:,0]*=-1
        ans=r.full(q,p.reshape(q.shape),np.ones((1,1),dtype='f'))
        self.assertEqual(ans['gain'],0)
        self.assertGreater(ans['ideal'],0)
        self.assertLessEqual(ans['ideal'],ans['target'])
    def test_extreme(self):
        x=np.zeros((1,3072),np.int16)
        y=np.full_like(x,-32768)
        for a,b in ((x,y),(y,x)):
            result=r.full(a,b,np.array([[2**-17]],'f'))
            self.assertLessEqual(result['ideal'],result['target'])
            self.assertGreaterEqual(result['upper'],result['target'])
            self.assertEqual(result['gain'],0 if a is y else result['ideal'])
        with self.assertRaises(ValueError):r.measure(np.zeros((1,3072)))
        with self.assertRaises(ValueError):r.measure(x[:,:127])
    def test_shears(self):
        rng=random.Random(31886)
        def nearest(z):
            return math.floor(z+F(1,2)) if z>=0 else math.ceil(z-F(1,2))
        for _ in range(2500):
            a=F(rng.randint(-16384,16384),16384)
            b=2*a/(1+a*a)
            x,y=rng.choices(range(-16384,16385),k=2)
            for k,h in [(b,F(7,4)),(F(nearest(b*16384),16384),F(25,8))]:
                u=x-nearest(a*y)
                v=y+nearest(k*u)
                w=u-nearest(a*v)
                if any(z< -32768 or z>32767 for z in [u,v,w]):continue
                self.assertLessEqual((w-(1-a*b)*x+b*y)**2+(v-(1-a*b)*y-b*x)**2,h*h)
                uu=w+nearest(a*v)
                yy=v-nearest(k*uu)
                self.assertEqual((uu+nearest(a*yy),yy),(x,y))
    def test_compatibility(self):
        import measure as m
        root=hashlib.sha256(b'radius').hexdigest()
        for i in (11,17,23):
            for k in (0,1,4,8):
                self.assertEqual(m.bm.header(i,root,k,9),m.expanded_header(i,root,k,9))
        for i in (3,24):
            with self.assertRaises(ValueError):m.expanded_header(i,root,0,5)
if __name__=='__main__':unittest.main()
