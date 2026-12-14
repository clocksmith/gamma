"""Small, independent arithmetic encoder and fault checks. No model data."""
from collections import Counter,defaultdict
from pathlib import Path
import shutil,sys,unittest
import numpy as np
import codec as w


def symbols(x,k):
    if k==8:
        yield 'literal',65536,x
        return
    if k in (0,9,10):
        yield 'first',256,x>>8
        yield ('second',bool(k==10 and x<256)),256,x%256
        return
    exponent=(x>>7)%256
    tail=x&127
    if k==1:yield 'number',32768,x&32767
    else:
        yield 'exponent',256,exponent
        if k in (2,3):yield ('mantissa',exponent if k==3 else None),128,tail
        elif k in (4,5):
            for i in range(6,-1,-1):yield ('bit',i,exponent if k==5 else None),2,(tail>>i)%2
        elif k==6:
            yield ('top',exponent),16,tail>>3
            yield ('bottom',tail>>3),8,tail%8
        else:raise ValueError(k)
    yield ('sign',(x&32767)==0),2,x>>15


def python_encoder(data,lengths,method,mode):
    n=2**32
    a,b=0,n
    seen=defaultdict(Counter)
    hidden=0;raw=[]
    pos=0
    for j,L in enumerate(lengths):
        ctx=[None,j%2,j][mode]
        for i in range(int(L)):
            for group,size,k in symbols(int(data[pos]),method):
                c=seen[ctx,group]
                total=size+sum(c.values())
                lo=k+sum(count for v,count in c.items() if v<k)
                hi=lo+1+c[k]
                if method!=8:c[k]+=1
                a,b=a+(b-a)*lo//total,a+(b-a)*hi//total
                while True:
                    if b<=n//2 or a>=n//2:
                        head=int(a>=n//2)
                        raw.extend([head]+[1-head]*hidden)
                        hidden=0
                        offset=head*n//2
                    elif a>=n//4 and b<=3*n//4:
                        offset=n//4;hidden+=1
                    else:break
                    a,b=2*(a-offset),2*(b-offset)
            pos+=1
    head=int(a>=n//4)
    raw.extend([head]+[1-head]*(1+hidden)+[0]*32)
    return np.packbits(raw,bitorder='big').tobytes()


class Tests(unittest.TestCase):
    def test_bits(self):
        rng=np.random.default_rng(60)
        lengths=np.array([8,6,10,7],'<u4')
        data=np.concatenate((np.array([0,0x8000,1,65535,0x7cff,0x7fff,0,0],'<u2'),
                             rng.integers(65536,size=23,dtype='<u2')))
        for k in [*range(7),8,9,10]:
            for mode in range(3):
                ref=python_encoder(data,lengths,k,mode)
                buf=w.channel(data,lengths,k,mode)
                self.assertEqual(buf,ref)
                self.assertTrue(np.array_equal(data,w.channel(None,lengths,k,mode,buf)))
                for bad in [buf[:-1],buf+b'x',b'',buf[:1]]:
                    with self.assertRaises(ValueError):w.channel(None,lengths,k,mode,bad)

    def test_large(self):
        lengths=np.array([32514,33022],'<u4')
        for data in [np.arange(65536,dtype='<u2'),np.zeros(65536,'<u2')]:
            for k in range(7):
                c=w.channel(data,lengths,k,1)
                self.assertTrue(np.array_equal(w.channel(None,lengths,k,1,c),data))

    def test_rebuild(self):
        import experiment
        lengths=np.array([121,11,10,16],'<u4')
        rng=np.random.default_rng(234)
        for width in (2,4):
            raw=rng.bytes(int(lengths.sum())*width)
            for k in range(7 if shutil.which('zstd') else 5):
                b=w.general(k,raw,width)
                self.assertEqual(w.unpack_general(k,b,width,len(raw)),raw)
            out,proof=experiment.compare(raw,1,lengths,width,generic=False)
            self.assertEqual(out[0],7)
            self.assertEqual(w.unpack_body(out[1],lengths,width),raw)
            with self.assertRaises(ValueError):w.unpack_body(out[1]+b'0',lengths,width)

    def test_format(self):
        self.assertEqual(w.HEADER.size,46)
        self.assertEqual(w.FIELD.size,12)
        for idx,size in zip(w.BOOK,w.FIXED_SIZES,strict=True):
            parts,width=w.dimensions(idx)
            self.assertEqual(width*int(parts.sum()),size)
            with self.assertRaises(ValueError):w.unpack(b'x'*50,idx)
            with self.assertRaises(ValueError):w.channel(np.empty(0,'<u2'),parts,7,22)


if __name__=='__main__':unittest.main()
