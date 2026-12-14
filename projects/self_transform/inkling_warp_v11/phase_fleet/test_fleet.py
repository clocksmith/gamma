"""Generated fixture only. No external weight input and no assessment splits."""
import io,unittest
from unittest.mock import patch
import numpy as np
import coords,labels,reader,writer,deploy as app


def tables():
    j=b''.join(labels.joint_parts())
    return j+b''.join(labels.pack(labels.parity(t)) for t in labels.SHAPES)*15


def site(seed):
    rng=np.random.default_rng(seed)
    q=rng.choice(coords.ALPH[5080:6120],(128,128))
    q[0,:4]=[0,32768,1,32769]
    return q


def perturb(data,i,sl,w,mask):
    return np.random.default_rng(mask*175+i+sl.start).normal(size=(sl.stop-sl.start,w))*1.e-5


class Test(unittest.TestCase):
    def test_tables(self):
        app.verify_cast()
        data=tables()
        for mode in labels.NAME:
            for mask in [1,7,15]:
                words=labels.obtain(data,mode,mask)
                self.assertEqual(reader.read_labels(data,mode,mask).tobytes(),words)
                writer.width_table(words)
        with self.assertRaises(ValueError):writer.width_table(bytes(171))
        with self.assertRaises(ValueError):reader.read_labels(data,2,0)
        with self.assertRaises(ValueError):writer.Writer(data,0,8)

    def test_invalid(self):
        data=tables()
        with self.assertRaises(ValueError):labels.obtain(data[1:],1,1)
        with self.assertRaises(ValueError):labels.obtain(data,2,16)
        with self.assertRaises(ValueError):labels.obtain(data,2,True)
        q=site(15)[:64]
        d=perturb(None,1,slice(0,64),128,1)
        y,n,r=coords.ordered(q,d)
        before=app.signatures([q,y])
        w=writer.Writer(data,1,1)
        large=bytes(2*q.size)
        with self.assertRaises(ValueError):
            w.place(y,q,d,1,0,large,coords.digest(large),0,len(large),n,r)
        points=coords.coord(y).copy()
        points[0]=points[1]
        with self.assertRaises(ValueError):w.encode(y,points,q,d,large[:200])
        with self.assertRaises(ValueError):w.encode(y,coords.coord(y),q,d.T,large[:200])
        self.assertEqual(before,app.signatures([q,y]))

    def test_destinations(self):
        # Brute force the physical tie break, including one-step choices
        # in trits and the switch from parity to the joint rule.
        rng=np.random.default_rng(81)
        q=site(13)[:64]
        d=perturb(None,1,slice(0,64),128,1)
        y,_,_=coords.ordered(q,d)
        pts=coords.coord(y)
        original=y.ravel()
        width=coords.LENGTH[original]
        lo=coords.LO[original]
        goal=(q.view('<f2').astype('f8')+d).ravel()
        body=rng.bytes(460)
        data=tables()
        for mode in labels.NAME:
            engine=writer.Writer(data,mode,3)
            z=engine.encode(y,pts,q,d,body).ravel()
            for j in sorted(set([265,266,267,900]+list(range(0,920,13)))):
                ids=pts[2*j:2*j+2].ravel()
                ids=ids[np.argsort(width[ids],kind='stable')]
                first=lo[ids]
                u=original[ids]
                a=width[ids].tolist()
                t=a.count(3)
                colors=(engine.prefix if j<266 else engine.raw)
                start={2:0,3:36,4:90}[t]
                values=labels.positions(t)
                def order(v):
                    mv=(v-u.astype('i4'))
                    b=v.view('<f2').astype('f8')
                    return (int(abs(mv).sum()),sum((b-u.view('<f2').astype('f8'))**2),
                            sum((b-goal[ids])**2))
                digit=(body[j//2]>>(4*(j%2)))&15
                opts=[first+np.array(x,'<u2') for i,x in enumerate(values) if colors[start+i]==digit]
                opts=[v for v in opts if np.max(abs(v-u.astype('i4')))<=1]
                self.assertTrue(np.array_equal(min(opts,key=order),z[ids]))

    @patch('deploy.src.delta',new=perturb)
    def test_two_sites(self):
        sites=[site(91),site(25)]
        base=app.signatures(sites)
        data=tables()
        spec=[tuple(z.shape) for z in sites]
        packet=np.random.default_rng(231).bytes(988)
        for kind in labels.NAME:
            old=0
            ranks=[None]*4
            states={0:base}
            for new in (1,3,7,6,4,0,4,6,0):
                before=app.signatures(sites)
                if new:
                    shape,_=app.reserve(sites,None,old,new,ranks,len(packet),base)
                    op=writer.Writer(data,kind,new)
                else:
                    op=shape=None
                args=(sites,None,old,new,ranks,base,op,packet,shape)
                s,_,_=app.transform(*args)
                self.assertEqual(before,app.signatures(sites))
                app.transform(*args,commit=s)
                self.assertEqual(s,states.setdefault(new,s))
                self.assertEqual(s,app.signatures(sites))
                old=new
                if not new:
                    ranks=[None]*4
                    continue
                stream=b''.join(z.tobytes() for z in sites)
                out=io.BytesIO()
                reader.read_all(io.BytesIO(stream),out,data,spec)
                out.seek(0)
                h=reader.TRAILER.unpack(out.read(reader.TRAILER.size))
                self.assertEqual(h[1:5],(kind,new,len(packet),4))
                self.assertEqual(packet,out.read(len(packet)))
                ranks=[]
                for i in range(4):
                    bits,sig=reader.INDEX.unpack(out.read(reader.INDEX.size))
                    ranks.append((bits,sig,out.read((bits+7)//8)))
                bad=ranks.copy()
                bad[-1]=(bad[-1][0],bytes(32),bad[-1][2])
                with self.assertRaises(ValueError):
                    app.transform(sites,None,new,0,bad,base,None,packet,None)
                self.assertEqual(s,app.signatures(sites))
                # Force the last strip's routing header away from its first digit.
                corrupted=bytearray(stream)
                ix=coords.coord(sites[-1][64:])[0,0]
                # A valid word sharing the bfloat16 cast can still invalidate the packet.
                short=sites[-1][64:].ravel()
                start=int(coords.LO[short[ix]])
                alternative=start+int(short[ix]==start)
                self.assertEqual(coords.CAST[alternative],coords.CAST[short[ix]])
                index=len(corrupted)-128*64*2+int(ix)*2
                corrupted[index:index+2]=alternative.to_bytes(2,'little')
                with self.assertRaises(ValueError):
                    reader.read_all(io.BytesIO(corrupted),io.BytesIO(),data,spec)
                corrupted[index:index+2]=(0x7c00).to_bytes(2,'little')
                with self.assertRaises(ValueError):
                    reader.read_all(io.BytesIO(corrupted),io.BytesIO(),data,spec)
            self.assertEqual(base,app.signatures(sites))


if __name__=='__main__':unittest.main()
