"""Independent generated numerical fixtures. No real factors."""
import itertools,random,math
import numpy as np
import screen as s
from graphs import need,cover_two,edges,R,L,FAMILIES,menu,PAY
from recover_graph import degree_chain,cover_pairs


def calculate(arr):
    out=[]
    for n in range(4,17):
        a=b=0
        for i in range(0,len(arr)-n+1,n):
            group=arr[i+1:i+n]
            a+=sum(group)<=2
            b+=cover_pairs([sum(group[j::4]) for j in range(4)])
        out.extend((a,b))
    for n in (4,8,16,32):
        v=0
        checks=[{z for z in range(1,n) if (z&x).bit_count()%2 and (z&y).bit_count()%2}
                for x in range(1,n) for y in range(1,n)]
        for i in range(0,len(arr)-n+1,n):
            ok={z for z in range(1,n) if not arr[i+z]}
            v+=all(not p.isdisjoint(ok) for p in checks)
        out.append(v)
    return out


def fixtures():
    rng=np.random.default_rng(9750)
    for p in (0,.14,.4,.9,1.):
        v=(rng.random(2105)<p).astype('u1')
        for n in (0,1,4,5,32,63,64,65,127,198,2051,2105):
            need(s.counts(v[:n]).tolist()==calculate(v[:n].tolist()))
    for k,name in enumerate(FAMILIES):
        seed=20+k
        adj=[edges(name,seed,r) for r in R]
        for v in (0,.08,.32,.7,1.):
            b=(rng.random(4*604+317)<v).astype('u1')
            values=s.tags(menu(name,seed),b)
            for j,observed in enumerate(values):
                target=0
                f=b[j*604+4:(j+1)*604].tolist()
                for mode,(r,graph) in enumerate(zip(R,adj,strict=True),1):
                    if degree_chain(graph,f,r+(k==0)) is not None:
                        target=mode;break
                need(observed==target)
    print('60 flag counts and 60 first modes agreed.')


def small():
    rng=np.random.default_rng(134500)
    candidates=[menu(k,1) for k in FAMILIES]
    for n in (0,1,2):
        y=rng.integers(0,31744,size=(16,512),dtype='u2')
        if n==1:y[:]=0x3c00
        if n==2:y|=32768
        cuts,full,short,patterns,ref=s.profile(y,candidates,True)
        p=s.reference(y)
        ordered=y.ravel()[p]
        need(sum(full)==len(ordered))
        for col,f in enumerate(s.CUTS):
            values=ordered[:len(p)-int(math.ceil(int(f)*len(p)/100))]
            starts=s.LO[values]
            ranges=s.LENGTH[values]
            near=(values>starts).astype('i4')+(values<starts+ranges-1).astype('i4')
            selected=np.flatnonzero(ranges>1)[s.FLAG:]
            checks=[len(values),int((near==2).sum()),int((near==1).sum()),len(selected),
                    int((ranges[selected]>2).sum())]
            need(cuts[:5,col].tolist()==checks)
            a,b=checks[-2:]
            msg=patterns[:,:b//604]
            for z in range(4):
                costs=[PAY[i] for i in msg[z]] if z<3 else [max(PAY[i],PAY[j]) for i,j in zip(msg[1],msg[2])]
                need(cuts[z+5,col]==a-b+b%604+sum(costs))
            if f==16:need(ref==dict(mixed=a,separate=b))
    print('All 102 service cuts, address ties and numerical widths agreed.')


if __name__=='__main__':fixtures();small()
