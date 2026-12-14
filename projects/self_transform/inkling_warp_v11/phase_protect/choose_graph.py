"""Train the graph and structured-code portfolios only on generated endpoint patterns."""
import ctypes as c
import os,sys,math,json,time,resource,hashlib
from itertools import product
from pathlib import Path
import numpy as np
from graphs import FAMILIES,PROFILES,R,PAY,menu,need,endpoints,intersection

P=c.c_void_p
lib=c.CDLL(os.environ['PC1_LIB'])
lib.rate.argtypes=[P,P,c.c_int,P]
lib.rate.restype=c.c_int

def modes(a,b):
    need(a.shape==(15,600,3) and a.dtype==np.uint8 and a.flags.c_contiguous)
    need(b.shape==(len(b),604) and b.dtype==np.uint8 and b.flags.c_contiguous)
    out=np.empty(len(b),'u1')
    rc=lib.rate(a.ctypes.data,b.ctypes.data,len(b),out.ctypes.data)
    need(rc==0)
    return out


def data(group):
    n=128 if group=='train' else 512
    return np.ascontiguousarray(np.vstack([endpoints(group,p,q,n) for p,q in PROFILES]))


def costs(x):
    return np.array(PAY,dtype='i4')[x]


def best(t):
    trial=[]
    for name in FAMILIES:
        values=[]
        for seed in range(32):
            m=modes(menu(name,seed),t)
            values.append(int(costs(m).sum()))
        j=values.index(max(values))
        trial.append(dict(family=name,seed=j,values=values,
                     graph=hashlib.sha256(menu(name,j)).hexdigest()))
    return trial


# An upper allowance for the fractional local encoders. A computation
# with big integers avoids ever rounding a control down by a floating ULP.
def charge(y,jobs,commands,n,name):
    good=int(np.count_nonzero(jobs))
    rem=y.size-n*len(jobs)
    baseline=rem+(len(jobs)-good)*(n-1)
    used=pow(int(commands),good)
    floor=used.bit_length()-1
    bits=baseline+floor+int((used & (used-1))!=0)
    return dict(label=name,length=n,successes=good,blocks=len(jobs),bits_ceil=bits)


def local(y):
    plans={}
    total=len(y)*604
    for n in range(4,17):
        q=total//n
        b=y.ravel()[:q*n].reshape(-1,n)[:,1:]
        z=b.sum(1)
        hist=np.sort(np.column_stack([b[:,i::4].sum(1) for i in range(4)]),axis=1)
        ok=(hist[:,3]<3)&(hist[:,0]==0)&((hist[:,2]<2)|(hist[:,1]==0))
        for name,flags,value in (('relative',z<=2,3**(n-2)),('shared',z<=2,3**(n-2)+1),
                                  ('two_shifts',ok,3**(n-3))):
            plans.setdefault(name,[]).append(charge(y,flags,value,n,name))
    for k in range(2,6):
        n=2**k
        a=1-y.ravel()[:total//n*n].reshape(-1,n)[:,1:]
        active=np.bitwise_or.reduce(a.astype('u4')<<np.arange(n-1,dtype='u4'),axis=1)
        can=np.ones(len(active),dtype=bool)
        for z in intersection(k):can&=(active&z)!=0
        plans.setdefault('quarter',[]).append(charge(y,can,2**(n-2+k),n,'quarter'))
    return plans


def headline(plans):
    return {k:max(v,key=lambda y:y['bits_ceil']) for k,v in plans.items()}


def approved(k,r):
    need(r['family']==k and len(r['values'])==32 and
         all(type(x)==int for x in r['values']) and
         r['seed']==r['values'].index(max(r['values'])))
    matrix=menu(k,r['seed'])
    need(hashlib.sha256(matrix).hexdigest()==r['graph'])
    return matrix


def calibration(trained):
    summary=[]
    for p,q in PROFILES:
        a=endpoints('check',p,q,512)
        lengths=local(a)
        alternatives=headline(lengths)
        b=int(a[:,4:].sum())
        z=int(a.sum())
        rec=dict(num=p,den=q,total=a.size,endpoints=z,available=b,
                 flags=4*len(a),local=lengths,best=alternatives,binary=a.size)
        all_trits=a.size-z
        # Every endpoint pair uses one free trit. Odd tails can carry
        # a single binary digit. That is stronger than consuming a lone trit.
        rec['balanced_free']=math.log2(3)*(a.size-z+z//2)+z%2
        rec['volume']=z+math.log2(3)*all_trits
        roster={}
        actual=[]
        for k,r in zip(FAMILIES,trained,strict=True):
            matrix=approved(k,r)
            pattern=modes(matrix,a)
            count=costs(pattern)
            actual.append(count)
            roster[k]=dict(modes=pattern.tobytes().hex(),bits=int(count.sum()),
                          rate=float(count.mean()/604),pattern=np.bincount(pattern,minlength=16).tolist())
        rec['strong_ordinary']=int(np.maximum(*actual[1:]).sum())
        rec['all']=roster
        summary.append(rec)
    return summary


def script():
    start=time.monotonic()
    proposals=best(data('train'))
    with open('structures.json','x') as handle:json.dump(proposals,handle,indent=1)
    answers=calibration(proposals)
    allow=(100*answers[2]['all']['graph']['bits']>=118*answers[2]['total'] and
           100*answers[3]['all']['graph']['bits']>=105*answers[3]['total'])
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    t=time.monotonic()-start
    need(t<3600 and rss<6*2**30)
    with open('rates.json','x') as file:
        json.dump(dict(selected=proposals,measurements=answers,authorize=allow,rss=rss,elapsed_s=t),
                  file,sort_keys=True,indent=1)
    for a in answers:
        print((a['num'],a['den']),[float('%.4f'%a['all'][k]['rate']) for k in FAMILIES],
              {k:round(w['bits_ceil']/a['total'],4) for k,w in a['best'].items()})
    print('Declared screen',allow)

if __name__=='__main__':script()
