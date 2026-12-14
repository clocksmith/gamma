"""Find fitted conditional powers of i and price certificates on known histograms.
The checker has a separate enumeration and no dependency on this module or solver.
"""
import json,math,os,resource,sys,time,warnings
from pathlib import Path
import numpy as np
from scipy import optimize as opt, sparse as sp
import scipy
import recount,profiles

DEN=10**6
SHAPES=(2,3,4)
LOOKUP=[36,54,81]
OPTIONS=dict(threads=1,parallel=False,random_seed=0)
NOW=time.monotonic


def need(x):
    if not x:raise ValueError('fitted decoder')


def read(s):return json.loads(Path(s).read_bytes())
def rss():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def covering(ids,n,rows):
    if len(ids)!=16:return None
    labels=np.full(n,16,'u1')
    for j,i in enumerate(sorted(ids)):
        a=list(rows[i])
        if (labels[a]<16).any():return None
        labels[a]=j
    return labels if max(labels)<16 else None


def pack(pts,table):
    # Subtract the default angle on each of two planes.
    z=[]
    for (a,b,c,d),u in zip(pts,table,strict=True):
        l,r=int(u)%4,int(u)//4
        z.append(int(((l-a-2*b)%4)+4*((r-c-2*d)%4)))
    return bytes(x+(y<<4) for x,y in zip(z[::2],(z+[0])[1::2],strict=True)).hex()


class Cells:
    def __init__(self,t,record):
        pts,h,d=recount.shape(t)
        rows=list(recount.allclasses(t))
        n=len(pts)
        self.rows=rows
        self.t=t
        self.pts=pts
        self.size=n
        self.original=np.array(record['code'],'u1')
        self.lookup={g:i for i,g in enumerate(rows)}
        need(len(rows)==len(self.lookup)==record['partitions'])
        self.sym=profiles.transformations(t,pts)
        ii=[];jj=[]
        price=np.empty((len(rows),n),dtype='u1')
        for j,C in enumerate(rows):
            ii.extend(C)
            jj.extend([j]*len(C))
            price[j]=d[list(C)].min(0)
        self.a=sp.csc_matrix((np.ones(len(ii)),(ii,jj)),shape=(n,len(rows)))
        self.a.sort_indices()
        self.price=price.astype('i8')
        self.fee=record['bound'][0]
        self.fallback=np.sort(d,axis=1)[:,:16].sum(axis=1,dtype='i8')
        need(price.max()<=4 and self.a.nnz==len(ii) and self.a.max()==1)

    def columns(self,code):
        return [self.lookup[tuple(np.flatnonzero(code==j).tolist())] for j in range(16)]

    def solve(self,h,mask):
        start=NOW()
        n=self.size
        need(len(h)==n and min(h)>=0 and sum(h)<=200000000)
        price=self.price@h
        raw=self.price[self.columns(self.original)].sum(0)
        init=raw[self.sym]@h
        best=int(np.argmin(init))
        y=self.original[self.sym[best]]
        choices=[(int(h@raw),'original',self.original),(int(init[best]),'symmetry',y)]
        ones=np.ones(n)
        # Enumerating all columns at once is small for four coordinates.
        result=opt.linprog(price,A_eq=self.a,b_eq=ones,bounds=(0,None),method='highs-ds',
                          options=dict(presolve=True,time_limit=30.,**OPTIONS))
        dual=np.zeros(n,'i8')
        if result.success:
            shadow=result.eqlin.marginals
            need(np.all(np.isfinite(shadow)) and max(abs(shadow))<1.e10)
            dual=np.floor(DEN*shadow).astype('i8')
            # Sparse exact sums, in the same order as csc columns.
            lhs=np.add.reduceat(dual[self.a.indices],self.a.indptr[:-1])
            violation=max(0,int((lhs-price*DEN).max()))
            dual-=violation
            new=covering(list(np.flatnonzero(result.x>.5)),n,self.rows)
            if new is not None:
                c=int(price[self.columns(new)].sum())
                choices.append((c,'linear',new))
        lhs=np.add.reduceat(dual[self.a.indices],self.a.indptr[:-1])
        slack=price*DEN-lhs
        need(slack.min()>=0)
        floor=int(min(h))*self.fee+int((h-min(h))@self.fallback)
        lower=max(floor,int((int(dual.sum())+DEN-1)//DEN))
        best=min(u[0] for u in choices)
        mip=None
        if best>lower:
            # Include the exact ties at zero if possible. Bound the integer search
            # to 4096 columns and always include the best available witness.
            cols=np.argsort(slack,kind='stable')[:4096]
            inc=[i for _,_,z in choices for i in self.columns(z)]
            cols=np.unique(np.r_[cols,inc])
            cost=slack[cols].astype('f8')/DEN
            milp=opt.milp(cost,integrality=1,bounds=opt.Bounds(0,1),
                     constraints=opt.LinearConstraint(self.a[:,cols],ones,ones),
                     options=dict(time_limit=20.,node_limit=10000,mip_rel_gap=0.,**OPTIONS))
            mip=int(milp.status)
            if milp.x is not None:
                code=covering(list(cols[milp.x>.5]),n,self.rows)
                if code is not None:
                    u=int(price[self.columns(code)].sum())
                    choices.append((u,'restricted',code))
        value,method,z=min(choices,key=lambda p:p[0])
        need(lower<=value<=choices[0][0])
        fields=dict(t=self.t,mask=mask,dual=dual.tolist(),turns=pack(self.pts,z),
               used=method,lp=int(result.status),mip=mip,lower=lower,upper=value,ordinary=choices[0][0],
               uniform=floor,seconds=NOW()-start,peak=rss())
        print(mask,self.t,method,'gap',value-lower,'reduction',choices[0][0]-value,
              's',round(fields['seconds'],3),flush=True)
        return fields


def main():
    begin=NOW()
    warnings.filterwarnings('ignore',message='Unrecognized options detected.*')
    record=read('../phase_four/classes.json')
    limit=read('../phase_many/verdict.json')
    need(limit['all_fit'] and len(record)==3)
    results=[]
    locations=[1]+list(range(2,16))
    dest=Path('prices')
    dest.mkdir()
    for k,t in enumerate(SHAPES):
        cells=Cells(t,record[k])
        for m in locations:
            s=sum(LOOKUP[:k])
            h=read('../phase_many/observed/s%02d.json'%m)['histogram']
            values=cells.solve(np.array(h[s:s+LOOKUP[k]],'i8'),m)
            with (dest/('t%d-state%02d.json'%(t,m))).open('x') as f:
                json.dump(values,f,indent=2,sort_keys=True,allow_nan=False)
                f.write('\n')
            results.append((m,t))
            need(NOW()-begin<3600 and rss()<2*2**30)
    with Path('trial.json').open('x') as f:
        json.dump(dict(choices=results,seconds=NOW()-begin,peak=rss(),
                       python=sys.version,scipy=scipy.__version__,numpy=np.__version__),f,sort_keys=True,indent=2)
        f.write('\n')


if __name__=='__main__':main()
