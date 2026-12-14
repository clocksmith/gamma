"""Independent four-coordinate treatment plus a 48-row full image verifier.

This test is disjoint from installation and undo. All local weight-derived
arrays die here before the first live mutation, including the sparse subsets.
"""
import hashlib
import numpy as np
from labels import G,LIMIT,need,labels,rendered,PREV
from owner import ORDERS
import cells_range as fixed
import expect

NAMES=('swap7','swap3','swap1','direct1','tags')
COLUMNS=np.array([[768*h+d,768*h+d+128,768*h+d+384,768*h+d+512]
                 for h in range(4) for d in range(128)])


class Relevant:
    """Index only the groups where some starting coordinate needs a carry."""
    def __init__(self,weights,ops):
        tag,self.tab=labels()
        words=weights.view('u4')
        rr=[]
        locations=[]
        for lo in range(0,len(words),48):
            slab=words[lo:lo+48]
            need(not np.any(slab&65535) and np.max(abs(slab.view('f4')))<=19/32,'BF16 start')
            rows,col=np.where((tag[slab[:,COLUMNS]>>16]!=0).any(axis=2))
            rr.append(rows+lo)
            locations.append(col)
        rows=self.rows=np.concatenate(rr)
        index=np.concatenate(locations)
        self.cols=COLUMNS[index]
        self.raw=weights[rows[:,None],self.cols]
        self.src=self.raw.view('u4')>>16
        self.initial=tag[self.src]
        self.ideal=np.floor(self.raw.astype('f8')*G+.5).astype('i8')
        self.terms={}
        for key,op in zip('ABC',ops):
            # Pair the two even elements with the two odd elements,
            # exchanging odd partners across neighboring triplets if asked.
            col=48*(index//128)+(24*(index%128))//128
            idx=np.stack([col,col+24],1)
            data=np.frombuffer(op.factors,'i1').reshape(192,5).astype('i8')
            t,u,v,x,y=[data[idx,j] for j in range(5)]
            mag=np.frombuffer(op.rows,'u1')[288+rows//24].astype('i8')<<op.shift
            sg=1-2*((np.frombuffer(op.rows,'u1')[rows//8]>>(rows%8))&1)
            factor=(mag*sg)[:,None]
            a=t*16
            den=expect.D**2+a*a
            b=np.sign(a)*((2*abs(a)*expect.D**2+den//2)//den)
            c=a
            if op.mode==4:b,c=u*16,v*16
            self.terms[key]=(op.mode,op.axis,a,b,c,u,v,x*factor,y*factor)

    def apply(self,n,letter):
        mode,axis,a,b,c,u,v,dx,dy=self.terms[letter]
        ay=slice(3,None,-2) if axis else slice(1,None,2)
        x=n[:,::2]
        y=n[:,ay]
        if mode in (1,3,4):
            x=x-expect.shift(a*y)
            y=y+expect.shift(b*x)
            x=x-expect.shift(c*y)
        if mode in (2,3):
            x=x+expect.shift(u*256*expect.LUT[((y+512)//1024)%1024])
            y=y+expect.shift(v*256*expect.LUT[((x+512)//1024)%1024])
        out=np.empty_like(n)
        out[:,::2]=x+dx
        out[:,ay]=y+dy
        return out

    def pick(self):
        widths=self.initial.copy()
        prev=np.array([0,0,0,1,0,0,0,3],dtype='i1')
        steps=0
        for _ in range(9):
            n,r=self.tab[widths,self.src].transpose(2,0,1)
            moved={'':n}
            taken=np.zeros(len(n),dtype=bool)
            change=np.zeros_like(n,dtype=bool)
            for key in ORDERS:
                z=moved[key]=self.apply(moved[key[:-1]],key[-1])
                fail=~fixed.good(widths,z,r)
                change[~taken]|=fail[~taken]
                taken|=fail.any(axis=1)
            if not taken.any():return widths,n,r,steps
            need((widths[change]>1).all(),'failed one-bit guarantee')
            widths[change]=prev[widths[change]]
            steps+=int(change.sum())
        raise ValueError('selection did not stop')

    def calculate(self):
        b,n,r,steps=self.pick()
        centers={'ideal':{'':self.ideal},'tags':{'':n}}
        left={}
        for k in (1,3,7):
            z=fixed.enum(k)[1][self.src]
            centers[k]={'':z[:,:,0]}
            left[k]=z[:,:,1]
        outcomes={}
        tagged={}
        for name in ORDERS:
            result=outcomes[name]={'fixed':{}}
            for k,ss in centers.items():
                ss[name]=self.apply(ss[name[:-1]],name[-1])
            goal=centers['ideal'][name]
            q=self.raw.astype('f8')+(goal-self.ideal)/G
            failure={}
            for k in left:
                z=centers[k][name]
                failure[k]=int((~fixed.good(k,z,left[k])).sum())
            for arm in NAMES:
                if arm=='tags':
                    word=tagged[name]=rendered(centers[arm][name],r,b)
                else:
                    k=int(arm[-1])
                    prior=bool(len(name)>1 and outcomes[name[:-1]]['fixed'][arm]['refused'])
                    if prior or failure[k]:
                        result['fixed'][arm]=dict(refused=True,prefix=prior,words=failure[k])
                        continue
                    z=centers[k][name]
                    if arm=='direct1':
                        word=rendered(z,left[k],np.ones_like(z))
                    else:
                        word=fixed.store(k,z,left[k])
                diff=word.view('f4')-q
                score=dict(refused=False,squared=float(np.sum(diff*diff)),
                           maximum=float(np.max(abs(diff),initial=0.0)))
                if arm=='tags':result['tags']=score
                else:result['fixed'][arm]=score
            old=b==0
            differed=old&(tagged[name]!=(goal/G).astype('f4').view('u4'))
            result['propagated']=int(differed.sum())
            if len(name)==1:
                other=[1,0,3,2] if self.terms[name][1]==0 else [3,2,1,0]
                need(not (differed&old[:,other]).any(),'old eligible pair changed')
        return outcomes,tagged,b,steps


def image(weight,ops):
    focus=Relevant(weight,ops)
    results,tagged,b,steps=focus.calculate()
    counts=[len(weight)*2048-b.size]+[0]*3
    for i,v in enumerate((0,1,3,7)):counts[i]+=int((b==v).sum())
    digests={k:hashlib.sha256() for k in ORDERS}
    for name in ORDERS:results[name].update(energy=0.,changed=0)
    for lo in range(0,len(weight),48):
        raw=weight[lo:lo+48]
        exact=np.floor(raw.astype('f8')*G+.5).astype('i8')
        ok=np.ones(raw.shape,dtype=bool)
        ia,iz=np.searchsorted(focus.rows,[lo,lo+len(raw)])
        where=(focus.rows[ia:iz,None]-lo,focus.cols[ia:iz])
        def update(prev,name):
            for j,op in enumerate(ops):
                letter='ABC'[j]
                if letter in name:continue
                label=name+letter
                cur=prev.copy()
                need(expect.group(cur,ok,op,lo)==0 and np.all(abs(cur)<LIMIT),'source envelope')
                goal=results[label]
                goal['energy']+=float(((cur-exact).astype('f8')**2).sum()/(G*G))
                # Exact values on unaffected groups. The third head in every
                # triplet passes through unchanged even when off the grid.
                out=(cur/G).astype('f4').view('u4')
                out.reshape(len(raw),8,3,128)[:,:,2]=raw.view('u4').reshape(len(raw),8,3,128)[:,:,2]
                out[where]=tagged[label][ia:iz]
                goal['changed']+=int((out!=raw.view('u4')).sum())
                digests[label].update(memoryview(out).cast('B'))
                if len(label)<3:update(cur,label)
        update(exact,'')
    for k in ORDERS:results[k]['digest']=digests[k].hexdigest()
    return dict(orders=results,counts=counts,steps=steps,groups=len(b),
                lowered=int((b!=focus.initial).sum()),addresses=int(b.size))
