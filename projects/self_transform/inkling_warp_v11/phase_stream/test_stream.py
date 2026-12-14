"""Generated numerical release cases only. Run with the pinned shared routines."""
import hashlib,sys,unittest,io,struct
from itertools import groupby
from unittest.mock import patch
import numpy as np
import coords,reader,writer,experiment as ex,partitions
from reference import NAMES,extract
from learn import Draw,random_key

def roster(h):
    return {k:bytes([i,h])+random_key(Draw('stream-unit-'+k),k,h)
            for i,k in enumerate(NAMES)}


def rare(mask,i,sl,w):
    return np.random.default_rng(480+mask+19*i+sl.start).normal(size=(sl.stop-sl.start,w))*1.e-5


def sample(seed,height=128,width=128):
    q=np.random.default_rng(seed).choice(coords.ALPH[5020:6190],(height,width))
    q[0,:6]=[0,32768,1,32769,17,32786]
    return q


class Check(unittest.TestCase):
    def test_intervals(self):
        ex.deploy.verify_cast()
        seen=0
        for key,g in groupby(range(65536),partitions.classify):
            words=list(g)
            if len(words)==9:
                parts=[words[:2],words[2:]]
            else:parts=[words]
            for p in parts:
                for w in p:
                    self.assertEqual(tuple(int(a[w]) for a in (coords.LO,coords.LENGTH,coords.CAST)),
                                     (p[0],len(p),key[1] if key[0]!=-1 else 0))
                    seen+=1
        self.assertEqual(seen,65536)

    def test_each_arm(self):
        for seed in (2,12):
            q=sample(seed,64,64)
            d=rare(3,1,slice(0,64),64)
            y,n,r=coords.ordered(q,d)
            capacity=(len(writer.locations(y))-writer.HEADER)//8
            for h in (16,64):
                for k,rule in roster(h).items():
                    size=capacity-30-len(r)
                    packet=hashlib.shake_256(bytes([seed,h])).digest(size)
                    x=writer.strip(y,q,0,0,3,packet,coords.digest(packet),0,size,n,r)
                    z,metric=writer.write(x,rule,simulate=True)
                    writer.check_words(x,z,q.view('f2').astype('f8')+d,metric)
                    self.assertEqual(reader.Reader(rule).extract(z,0,0),
                                     (packet,reader.INDEX.pack(n,coords.digest(q))+r))
                    self.assertTrue(np.array_equal(coords.starting(z,d,n,r),q))
                    # Slow explicit complex reader over every leg.
                    a=z.ravel()[x['where'][writer.HEADER:]]
                    values=((coords.LENGTH[a]<<4)+a-coords.LO[a]).tolist()
                    recovered=[]
                    for begin,length,_,m in x['meta']:
                        recovered.extend(extract(values[begin:begin+length],int(m),rule[2:],k,h))
                    self.assertEqual(recovered,x['data'].tolist())
                    # A changed magic bit, changed command digit or invalid word fails.
                    for offset in (0,writer.HEADER,-1):
                        v=z.copy()
                        index=x['where'][offset]
                        j=v.ravel()[index]
                        v.ravel()[index]=j+1 if j==coords.LO[j] else j-1
                        if offset==-1:v.ravel()[index]=31744
                        with self.assertRaises(ValueError):reader.Reader(rule).extract(v,0,0)

    def test_checked(self):
        for pair in ((1,1),(13,1),(48,0),(65536,65536)):
            with self.assertRaises(ValueError):writer.legs(*pair)
        for data in (b'',bytes(50),bytes([6,64])+bytes(48),bytes([3,16])+bytes(48)):
            with self.assertRaises(ValueError):reader.Reader(data)
        for amount in (1,16,17,31,32,33,655,24576):
            for n in [amount*8,amount*9,amount*12]:
                if n>196608:continue
                m=writer.legs(n,amount)
                self.assertEqual(tuple(map(int,m.sum(0)[[1,3]])),(n,amount*4))

    def test_chain(self):
        original=[sample(19),sample(25)]
        sites=[v.copy() for v in original]
        base=ex.signatures(original)
        rules=roster(16)
        k='coupled'
        bank=hashlib.shake_256(b'unit-test-numeric').digest(3160)
        ranks=[None]*4
        old=0
        def delta(a,i,sl,w,mask):return rare(mask,i,sl,w)
        with patch.object(ex.src,'delta',delta):
            for new in (1,3,7,15,14,4,0):
                pos,_,_=ex.reserve(sites,None,old,new,ranks,len(bank),base) if new else (None,0,[])
                before=ex.signatures(sites)
                res,ordinary,_=ex.run(sites,None,old,new,ranks,base,rules,k,bank,pos)
                self.assertEqual(ex.signatures(sites),before)
                if new:
                    with self.assertRaises(ValueError):
                        ex.run(sites,None,old,new,ranks,base,rules,k,bank,[0,0,0,0,0])
                    self.assertEqual(before,ex.signatures(sites))
                ex.run(sites,None,old,new,ranks,base,rules,k,bank,pos,commit=res)
                self.assertEqual(ex.signatures(sites),res)
                if not new:break
                output=io.BytesIO()
                data=io.BytesIO(b''.join(x.tobytes() for x in sites))
                reader.read_all(data,output,rules[k],tuple(v.shape for v in sites))
                output.seek(0)
                head=reader.TRAILER.unpack(output.read(reader.TRAILER.size))
                self.assertEqual(head[1:6],(4,new,len(bank),4,coords.digest(bank)))
                self.assertEqual(output.read(len(bank)),bank)
                ranks=[]
                for _ in range(4):
                    bits,sig=reader.INDEX.unpack(output.read(reader.INDEX.size))
                    ranks.append((bits,sig,output.read((bits+7)//8)))
                self.assertFalse(output.read(1))
                old=new
        self.assertEqual(base,ex.signatures(sites))

if __name__=='__main__':unittest.main()
