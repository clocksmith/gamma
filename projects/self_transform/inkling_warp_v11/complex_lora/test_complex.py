import unittest,math,struct
import torch as t
import complex_map as C,train_functions as F

def fixture():
    t.set_num_threads(1)
    t.manual_seed(31)
    q=t.randint(-14544,14544,(100,256),dtype=t.int16)
    s=t.full((100,1),2.**-19)
    a,b=t.randn(32,256)*.01,t.randn(100,32)*.01
    target=b.double()@a.double()
    u,v,d=F.svd(a,b,1.)
    levels=t.stack((target.square().mean().sqrt(),(q.double()*s).square().mean().sqrt()))
    return q,s,u,v,target,levels

class Cases(unittest.TestCase):
    def setUp(self):
        self.q,self.s,self.u,self.v,self.target,self.levels=fixture()
        self.root=C.sha(self.q,self.s)
    def test_all(self):
        for arm in C.ARMS:
            c=F.initial(arm,self.u,self.v,self.levels)
            opt,trace=F.fit(arm,c,self.q,self.s,self.target,4)
            raw=C.encode(arm,17,self.root,opt)
            self.assertEqual(len(raw),1680)
            name,a=C.decode(raw,17,self.root,self.q.shape)
            self.assertEqual(name,arm)
            if trace:self.assertTrue(all(x>0 for x in trace[0]['factor_grad']))
            res=C.apply_pair(self.q,self.s,raw,17,self.root,self.target)
            self.assertGreater(res['apply']['changed'],0)
            self.assertTrue(math.isfinite(res['relative']))
            with self.assertRaises(ValueError):C.decode(bytes([0])+raw[1:],17,self.root,self.q.shape)
            with self.assertRaises(ValueError):C.decode(raw,23,self.root,self.q.shape)
    def test_overflow(self):
        c=F.initial('linear',self.u,self.v,self.levels)
        self.q[-1].fill_(32767)
        before=C.sha(self.q,self.s)
        raw=C.encode('linear',23,before,c)
        with self.assertRaisesRegex(ValueError,'pair overflow'):
            C.transition(self.q,self.s,raw,23,before,before)
        self.assertEqual(before,C.sha(self.q,self.s))
    def test_independent_inverse(self):
        # A scalar implementation of every operation, including the two nested shears.
        c=F.initial('radial',self.u,self.v,self.levels)
        c.fn=t.tensor([.2,-.08,.07,.31,-.29,.1,.12,-.25])
        raw=C.encode('radial',17,self.root,c)
        arm,m=C.decode(raw,17,self.root,self.q.shape)
        out=C.lift(self.q,self.s,m.u@m.v,arm,m)
        D,W=m.level.tolist()
        f=m.fn.tolist()
        def rn(x):return int(math.copysign(math.floor(abs(x)+.5),x))
        for i in range(0,100,5):
            j=2*i
            x,y=self.q[i,j:j+2].tolist()
            S=self.s[i,0].item()
            z=complex(*[sum(float(m.u[i,l])*float(m.v[l,k]) for l in range(8))/D for k in [j,j+1]])
            rho=abs(z)**2/(1+abs(z)**2)
            angle=.5*math.tanh(f[7])*rho
            z*=complex(math.cos(angle),math.sin(angle))*(1+.5*math.tanh(f[6])*rho)
            a=.25*D/W*math.tanh(f[0]+f[1]*z.real+f[2]*z.imag)
            a=max(-.125,min(.125,a))
            x-=rn(a*y)
            y+=rn((2*a/(1+a*a))*x)
            x-=rn(a*y)
            x+=rn(.5*D/S*math.tanh(f[3])*math.sin(math.exp(f[5])/W*S*y))
            y+=rn(.5*D/S*math.tanh(f[4])*math.sin(math.exp(f[5])/W*S*x))
            x+=rn(D*z.real/S)
            y+=rn(D*z.imag/S)
            self.assertEqual(out[i,j:j+2].tolist(),[x,y])
        self.assertTrue(t.equal(C.lift(out,self.s,m.u@m.v,arm,m,undo=True),self.q))

if __name__=='__main__':
    unittest.main()
