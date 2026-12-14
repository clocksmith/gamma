"""Exercise both catalogs, planted maps and finite-state failure paths."""
from dataclasses import replace
import sys,unittest,itertools
from fit_cells import *
from grouping import response,approximate


def build(rng,axis,mode):
    m=8 if mode!=5 else 10
    out=[]
    for k in code.SITES:
        u=rng.integers(-128,128,(4,m,5))
        if mode in (0,5):u[:,:,:3]=0
        if mode==1:u[:,:,1:3]=0
        if mode==2:u[:,:,0]=0
        u[:,:,3:]=rng.integers(-2048,2048,(4,m,2))
        r=rng.integers(4,size=H)
        col=rng.integers(m,size=W//2)
        out.append(code.section(k,axis,mode,2,r,col,u))
    return tuple(out)


class Tests(unittest.TestCase):
    def test_choices(self):
        rng=np.random.default_rng(158)
        for axis in range(4):
            for tag in range(6):
                u=build(rng,axis,tag)
                raw=code.frame(u)
                self.assertEqual(code.read(raw),u)
                for bad in (raw[:-1],raw+bytes(1),bytes(4092),raw[:22]+bytes(1)+raw[23:-32]):
                    with self.assertRaises(ValueError):code.read(bad)
                if tag==5:
                    for j in (20+576,20+1344-8):
                        b=bytearray(raw[:-32])
                        b[j:j+5]=bytes([255]*5)
                        with self.assertRaises(ValueError):code.read(bytes(b)+sha(b))
                for x in (replace(u[0],axis=4),replace(u[0],row=b'\4'*H),replace(u[0],col=b'\12'*(W//2))):
                    with self.assertRaises(ValueError):x.wire()

    def test_reference(self):
        rng=np.random.default_rng(230)
        api=code.kernel(HOME)
        for axis in range(4):
            np.testing.assert_array_equal(axes(axis),ref.pairs(axis))
            for mode in range(6):
                u=build(rng,axis,mode)[0]
                w=rng.integers(-1000000,1000000,(5,W)).astype('f4')/np.float32(GRID)
                w[0,:6]=[np.float32('.001'),-0.,2.,0.,-2.,1.]
                raw=w.tobytes()
                y,sk=ref.offline(w,u)
                for direction,expected in [(1,y.tobytes()),(-1,raw)]:
                    op=code.Operation(axis,0 if mode==5 else mode,2,u.m,direction,u.row,u.col,u.coeff)
                    counts=(c.c_int64*3)()
                    entry=w.tobytes()
                    for flag in [0,1]:
                        rc=api(w.ctypes.data,len(w),1,c.byref(op),flag,counts)
                        self.assertEqual(rc,0)
                        self.assertEqual(w.tobytes(),expected if flag else entry)
                        self.assertEqual(counts[0],sk)

    def test_late_rejection(self):
        # Only projection three overflows in cell (3,7) at the last row/pair.
        x={k:np.zeros((H,W),'f4') for k in code.SITES}
        x[23][-1,-1]=np.float32(2.-1./GRID)
        root=anchors(x)
        rt=code.Stack(x,HOME,root)
        r=np.zeros(H,'i4')
        col=np.zeros(W//2,'i4')
        r[-1]=3
        col[-1]=7
        f=np.zeros((4,8,5),'i4')
        f[0,0,3]=22
        f[3,7,4]=1
        frame=code.frame([code.section(k,3,0,0,r,col,f) for k in x])
        with self.assertRaisesRegex(ValueError,'23'):rt.move([frame])
        self.assertEqual(anchors(x),root)
        # The next program would undo the overflow. Its predecessor must still fail.
        inverse=code.frame([code.section(k,3,0,0,r,col,-f) for k in x])
        with self.assertRaisesRegex(ValueError,'23'):rt.move([frame,inverse])
        self.assertEqual(anchors(x),root)
        self.assertNotEqual(rt.move([inverse])['sha'],root)
        self.assertEqual(rt.move([])['sha'],root)

    def test_two_bit(self):
        rng=np.random.default_rng(6201)
        for _ in range(80):
            v=rng.normal(size=5)
            q=response(v)
            best=np.sum((v-q)**2)
            for pattern in itertools.product((1,3),repeat=5):
                a=np.asarray(pattern)*np.sign(v)
                g=np.float16((a@v)/(a@a))
                self.assertLessEqual(best,((v-a*g)**2).sum()+1e-11)

    def test_search(self):
        rng=np.random.default_rng(8)
        fn=fitter()
        for _ in range(40):
            w=rng.integers(-5_000_000,5_000_000,(100,2),dtype='i4')
            d=rng.normal(size=(100,2))*450
            f,e=solve((w,d),fn,1,False)
            self.assertLessEqual(e[3],min(e[:3])+1.e-8)
            for i,v in enumerate(f):
                t=np.zeros((4,8,5),'i4')
                t[0,0]=v
                s=code.section(11,3,i,1,np.zeros(H,'u1'),np.zeros(W//2,'u1'),t)
                x=np.zeros((1,W),'f4')
                x[0,:200]=w.ravel()/float(GRID)
                val,_=ref.offline(x,s)
                cost=np.sum((d-(val[0,:200].astype('f8')*GRID-w.ravel()).reshape(100,2))**2)
                self.assertLess(abs(cost-e[i]),1.e-5)


if __name__=='__main__':unittest.main()
