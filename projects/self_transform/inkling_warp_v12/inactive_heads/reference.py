"""Exact physical and effective destinations. Enumerate the BF16 alphabet.

The labels 'index' and 'masked' differ only in the location of the fields.
Forward-only, from scratch per tile. This script has no access to the live writer.
"""
from collections import Counter
from pathlib import Path
import json,hashlib,math,sys
import numpy as np
import direct as d
import oracle as grid
from pooled import pooled

HERE=Path(__file__).resolve().parent
need=grid.need
AREA=np.broadcast_to((np.arange(3072)%384<256)[None,:],(32,3072))
SAFE=~AREA
TAG=0x4000
B=32
POSITIONS=32768


class Stamp:
    def __init__(self):
        self.body=hashlib.sha256()
        self.leaves=hashlib.sha256()

    def push(self,data):
        need(data.flags.c_contiguous,'physical order')
        self.body.update(data)
        self.leaves.update(hashlib.sha256(data).digest())

    def seal(self):
        return dict(flat=self.body.hexdigest(),tree=self.leaves.hexdigest())


def encode(raw,e,tab):
    """Return positions, preimage costs per tile and the packed index."""
    sizes=tab[(e.astype('i4')-grid.LOW)[:,None],raw]
    records=sizes[AREA]
    f=records[records[:,0]>0]
    pos=np.arange(15,dtype='u2')
    bits=((f[:,1,None]>>pos)&1)[pos<f[:,0,None]].astype('u1')
    need(len(bits)<=POSITIONS and not (raw&TAG).any(),'carrier capacity')
    field=np.zeros(POSITIONS,'u2')
    field[:len(bits)]=bits
    field<<=14
    packed=np.packbits(bits,bitorder='little')
    return field,bits,packed


def multiplicities():
    """Counts of *actual candidates*, before rounding their code lengths."""
    sizes={}
    for e in range(grid.LOW,grid.HIGH+1):
        x=grid.floats(grid.SIGNED).astype('d')/(2.**e)
        n=np.rint(x).astype('i8')
        m=np.bincount(n[abs(n)<=128]+128,minlength=257)
        sizes[e]=m
    return sizes


def minimum(q,e,sizes):
    # The row maximum forcing the step has no ambiguity. The choices of
    # reconstructed small coordinates therefore leave every exponent invariant.
    need((abs(q).max(1)>12288).all(),'step anchor')
    groups=Counter()
    for j,v in enumerate(e):
        r=q[j,AREA[j]]
        nums=sizes[int(v)][r[abs(r)<=128]+128]
        n,f=np.unique(nums[nums>1],return_counts=True)
        groups.update({int(k):int(b) for k,b in zip(n,f)})
    return math.prod(pow(n,count) for n,count in groups.items())


def decoded(data,h,masked):
    value=data.view('<i2').astype('d')*h
    other=data[SAFE]
    if masked:other=other & 0xbfff
    value[SAFE]=grid.floats(other)
    return value.astype('<f4')


def closure(stream):
    old=grid.read(HERE/'../integer_complex/destinations.json')
    raw=d.packets()
    book={k:d.gs.decode(v) for k,v in raw.items()}
    need(old['packets']=={k:grid.sha(v) for k,v in raw.items()},'programs')
    tab,_=grid.derive()
    sizes=multiplicities()
    accum=1
    payload=bytearray()
    out=dict(sites={},packets=old['packets'],blocks=[])
    offsets=[0]
    for i,s in enumerate(grid.SITES):
        previous=old['sites'][s]
        name=previous['results']['side']
        source=Stamp()
        powers=hashlib.sha256()
        stats={k:{t:Stamp() for t in ('index','masked','decoded','prior')} for k in d.ACTIVE}
        errors={k:[0.,0.] for k in d.ACTIVE}
        limits=[0,0]
        visible=[0,0]
        for first in range(0,2304,B):
            inp=stream.read(B*3072*2)
            w=np.frombuffer(inp,dtype='<u2').reshape(B,3072)
            source.push(w)
            x=grid.floats(w).astype('d')
            e,h,q,_,_=pooled(w,tab)
            powers.update(e)
            where,bits,packed=encode(w,e,tab)
            count=minimum(q,e,sizes)
            accum*=count
            out['blocks'].append([len(bits),int(bits.sum()),(count-1).bit_length()])
            payload.extend(packed.tobytes())
            offsets.append(len(payload))
            q23=np.floor(x*d.F+.5).astype('i8')
            high={'':q23}
            low={'':q.astype('i8')}
            for key in d.ACTIVE:
                if key:
                    step=book[key[-1]][i]
                    high[key]=d.edit(high[key[:-1]],step,first,1.,visible)
                    low[key]=d.edit(low[key[:-1]],step,first,d.F*h,limits)
                v=low[key].astype('<i2')
                need(np.array_equal(v[SAFE],q[SAFE]) and np.array_equal(high[key][SAFE],q23[SAFE]),'touched passive head')
                stats[key]['prior'].push(v)
                small=v.view('<u2').copy()
                small[SAFE]=w[SAFE]
                marked=small.copy()
                marked[SAFE]|=where
                stats[key]['index'].push(small)
                stats[key]['masked'].push(marked)
                y=decoded(marked,h,True)
                z=decoded(small,h,False)
                need(np.array_equal(y.view('u4'),z.view('u4')) and
                     np.array_equal(y[SAFE].view('u4'),grid.floats(w[SAFE]).view('u4')),'effective bits')
                stats[key]['decoded'].push(y)
                shift=(high[key]-q23)/d.F
                errors[key][0]+=float(np.sum(shift**2))
                errors[key][1]+=float(np.sum((y.astype('d')-x-shift)**2))
        actual=source.seal()
        need(actual['flat']==previous['source'] and powers.hexdigest()==previous['exponents'],'input digest')
        need(limits[0]>=-32768 and limits[1]<=32767,'integer bound')
        states={}
        for key in d.ACTIVE:
            values={t:v.seal() for t,v in stats[key].items()}
            norm,err=errors[key]
            need(all(values['prior'][k]==name[key][k] for k in ('flat','tree')),'original grid reference')
            need(math.isclose(norm,name[key]['energy'],rel_tol=1.e-11) and err<=name[key]['error'],'error veto')
            states[key]=dict(values,energy=norm,error=err)
        out['sites'][s]=dict(source=actual,exponents=powers.hexdigest(),states=states,limits=limits)
        print('reference',s,len(payload),'total index bytes',file=sys.stderr,flush=True)
    need(not stream.read(1),'trailing input')
    out.update(side_bytes=len(payload),side=grid.sha(payload),offsets=grid.sha(np.array(offsets,'<u4')),
               offset_bytes=4*len(offsets),min_bits=(accum-1).bit_length())
    return out


if __name__=='__main__':
    need(sys.argv[1:]==['--stream'],'stream')
    print(json.dumps(closure(sys.stdin.buffer),sort_keys=True,indent=1,allow_nan=False))
