"""Minimum squared disturbance in a reversible binary16 merge. All costs exact."""
from collections import Counter
from math import comb
import numpy as np
from choices import assignments,bins,subset,rank,turn as original,need,Capacity

PAIRED=('exchange','disjoint')
KINDS=PAIRED+('bit',)

def exp(x):return max(0,((int(x)&32767)>>10)-1)

def partition(row,free,binary=False):
    """Coordinate lists in invariant order, grouped by the cost of a pair or a single bit."""
    if binary:
        order=np.flatnonzero(free)
        order=order[np.argsort(row[order]&32767,kind='stable')]
        e=((row[order]&32767)>>10).astype('i4')-1
        np.maximum(e,0,out=e)
        a,n=np.unique(e,return_counts=True)
        return order,{v:[(i,k,0)] for v,i,k in
                      zip(a.tolist(),(np.cumsum(n)-n).tolist(),n.tolist(),strict=True)}
    order,groups=bins(row,free)
    blocks={}
    if groups:
        e=((row[order[[o for o,_,_ in groups]]]&32767)>>10).astype('i4')-1
        for k,t in zip(e.tolist(),groups,strict=True):blocks.setdefault(max(0,k),[]).append(t)
    return order,blocks

def profiles(blocks):
    return {e:Counter((min(a,b),max(a,b)) for _,a,b in g) for e,g in blocks.items()}

def coefficients(profile,cap,kind):
    if kind!='exchange':
        n=sum(((a+b) if kind=='bit' else a)*m for (a,b),m in profile.items())
        return [comb(n,i) for i in range(min(n,cap)+1)]
    # Bin profiles contain only usable two-sided bins for the histogram arms.
    n=profile.get((1,1),0)
    p=[comb(n,i) for i in range(min(n,cap)+1)]
    for (a,b),m in profile.items():
        if (a,b)==(1,1):continue
        v=[comb(a,i)*comb(b,i) for i in range(min(a,cap)+1)]
        for _ in range(m):
            t=p+[0]*min(len(v)-1,cap+1-len(p))
            for i in range(1,len(v)):
                for j in range(min(len(p),cap+1-i)):t[i+j]+=p[j]*v[i]
            p=t
    return p

class Counting:
    """Cumulative cardinalities evaluated from expensive to cheap, memoized per row."""
    def __init__(self,profile,kind):
        self.kind=kind
        self.groups=profile
        self.steps=[(e,4**e) for e in sorted(profile)]
        self.top=len(self.steps)-1
        self.cache={}
        self.polys={}
        self.limits=[]
        self.maxima=[]
        cost=0
        for e,u in self.steps:
            n=sum(((a+b) if kind=='bit' else a)*m for (a,b),m in profile[e].items())
            cost+=u*n
            self.maxima.append(n)
            self.limits.append(cost)
        self.limit=cost
    def coeff(self,i,d):
        d=min(d,self.maxima[i])
        a=self.polys.get(i)
        if a is None or len(a)<=d:
            a=coefficients(self.groups[self.steps[i][0]],d,self.kind)
            self.polys[i]=a
        return a
    def cdf(self,i,c):
        if c<0:return 0
        if i<0 or c<self.steps[0][1]:return 1
        if c>self.limits[i]:c=self.limits[i]
        if c<self.steps[i][1]:return self.cdf(i-1,c)
        key=(i,c)
        if key in self.cache:return self.cache[key]
        u=self.steps[i][1]
        length=min(self.maxima[i],c//u)+1
        a=self.coeff(i,length-1)
        v=sum(a[j]*self.cdf(i-1,c-j*u) for j in range(length))
        self.cache[key]=v
        return v
    def exact(self,i,c):return self.cdf(i,c)-self.cdf(i,c-1)
    def minimum(self,K):
        need(K>=1,'capacity')
        if K==1:return 0
        if not self.limit:raise Capacity('empty support')
        u=self.steps[0][1]
        b=self.limit//u
        lo,hi=0,1
        while self.cdf(self.top,hi*u)<K:
            if hi==b:raise Capacity('insufficient assignments')
            lo,hi=hi,min(b,4*hi)
        while hi-lo>1:
            m=(lo+hi)//2
            if self.cdf(self.top,m*u)<K:lo=m
            else:hi=m
        return hi*u
    def choice(self,i,j,g,v):
        """Rank/unrank among assignments of one exponent at one fixed cardinality."""
        encode=type(v) is int
        if self.kind=='exchange':
            a=self.coeff(i,j)
            first=sum(a[:j])
            n=first+a[j]
            if encode:
                _,p=assignments(g,n,r=first+v)
                return [x for pair in p for x in pair]
            _,r=assignments(g,n,bits=v)
            need(first<=r<n,'unbalanced')
            return r-first
        if self.kind=='bit':
            o,n,_=g[0]
            if encode:return [o+x for x in subset(n,j,v)]
            need(all(o<=x<o+n for x in v),'cell outside group')
            return rank([x-o for x in v])
        pairs=[(o+m,o+a+m) for o,a,b in g for m in range(min(a,b))]
        if encode:return [x for m in subset(len(pairs),j,v) for x in pairs[m]]
        bits=set(v)
        p=[m for m,(x,y) in enumerate(pairs) if x in bits and y in bits]
        need(2*len(p)==len(v),'not fixed pairs')
        return rank(p)
    def unrank(self,groups,r):
        cost=self.minimum(r+1)
        c=cost
        r-=self.cdf(self.top,c-1)
        changed=[]
        for i in reversed(range(len(self.steps))):
            if not c:break
            e,u=self.steps[i]
            if u>c:continue
            cap=min(self.maxima[i],c//u)
            a=self.coeff(i,cap)
            for j in range(cap+1):
                lower=self.exact(i-1,c-j*u)
                n=a[j]*lower
                if r>=n:r-=n;continue
                select,r=divmod(r,lower)
                if j:changed+=self.choice(i,j,groups[e],select)
                c-=j*u
                break
            else:raise ValueError('could not unrank')
        need(not c and not r,'incomplete assignment')
        return cost,changed
    def inverse(self,groups,changed):
        r=cost=0
        size=1 if self.kind=='bit' else 2
        for i,(e,u) in enumerate(self.steps):
            indices=changed.get(e)
            if not indices:continue
            n=len(indices)//size
            need(n*size==len(indices) and n<=self.maxima[i],'invalid count')
            v=self.choice(i,n,groups[e],indices)
            s=self.exact(i-1,cost)
            a=self.coeff(i,n)
            need(0<=v<a[n] and 0<=r<s,'bad local choice')
            cost+=n*u
            r+=v*s+sum(a[j]*self.exact(i-1,cost-j*u) for j in range(n))
        return cost,r+self.cdf(self.top,cost-1)

def turn(row,free,K,value,method):
    if method not in KINDS:return original(row,free,K,value,method)
    encode=type(value) is int
    order,g=partition(row,free,method=='bit')
    table=Counting(profiles(g),method)
    largest=table.minimum(K)
    if encode:
        need(0<=value<K,'source rank')
        cost,f=table.unrank(g,value)
        need(cost<=largest,'excess cost')
        return largest,order[f]
    need(len(value)==len(set(value)) and all(0<=i<len(row) for i in value),'indices')
    back=np.full(len(row),-1,dtype='i4')
    back[order]=np.arange(len(order))
    v={}
    for i in value:
        j=int(back[i])
        need(j>=0,'protected cell')
        e=exp(row[i])
        need(e in g,'absent exponent')
        v.setdefault(e,[]).append(j)
    for a in v.values():a.sort()
    cost,index=table.inverse(g,v)
    need(cost<=largest and 0<=index<K,'noncanonical code')
    return largest,index
