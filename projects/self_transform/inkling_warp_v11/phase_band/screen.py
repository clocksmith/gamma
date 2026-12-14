"""Screen the number of guaranteed requests. No carrier is written."""
from pathlib import Path
from functools import lru_cache
import hashlib,ctypes,math
import numpy as np
import sources as src
from coords import P,I,lib,words,require,PILOT,LO,LENGTH,CAST
from graphs import menu,FAMILIES,PAY,R,L,intersection

for tag,params in dict(order_words=[I,P,P,P],score_menu=[I,P,P,P],
                       prepare_masks=[P],small_counts=[P,I,P]).items():
    fn=getattr(lib,tag)
    fn.argtypes=params
    fn.restype=I
COLUMNS=np.concatenate([intersection(k) for k in (2,3,4,5)]).astype('<u4')
require(len(COLUMNS)==650 and lib.prepare_masks(COLUMNS.ctypes.data)==0,'reference masks')

PRICES=np.array(PAY,'i4')
CUTS=np.arange(12,46,dtype='i4')
FLAG=PILOT*8
SELECT=16
BODY=604
LENGTHS=('singleton','binary','end','middle','bits','free')
NAMES=FAMILIES+('ordinary_max',)
PUBLIC=71500900


def chosen():
    a=src.read('../phase_protect/rates.json')
    z=src.read('../phase_protect/structures.json')
    require(a['authorize'] and a['selected']==z and
            src.read('../phase_fleet/verdict.json')['pass_paths'],'eligibility')
    codes=[]
    for k,s in zip(FAMILIES,z,strict=True):
        require(s['family']==k and s['seed']==s['values'].index(max(s['values'])),'calibration')
        b=menu(k,s['seed'])
        require(s['graph']==hashlib.sha256(b).hexdigest(),'menu')
        codes.append(b)
    return codes


def order(y):
    words(y)
    p=np.empty(y.size,'<u4')
    require(lib.order_words(y.size,y.ctypes.data,CAST.ctypes.data,p.ctypes.data)==0,'sort')
    return p


def reference(y):
    z=CAST[y.ravel()]&32767
    return np.lexsort((-np.arange(y.size),z)).astype('<u4')


def counts(b):
    require(b.ndim==1 and b.dtype==np.uint8 and b.flags.c_contiguous,'count bits')
    x=np.empty(30,'<i4')
    require(lib.small_counts(b.ctypes.data,len(b),x.ctypes.data)==0,'small controls')
    return x


def tags(table,arr):
    require(arr.dtype==np.uint8 and arr.flags.c_contiguous and arr.ndim==1 and
           table.dtype==np.uint8 and table.shape==(15,L,3) and table.flags.c_contiguous,'input')
    n=len(arr)//BODY
    modes=np.empty(n,'u1')
    if n:
        require(lib.score_menu(n,arr.ctypes.data,table.ctypes.data,modes.ctypes.data)==0,'mode')
    return modes


def schedule(y,order):
    x=y.ravel()[order]
    size=LENGTH[x]
    position=x-LO[x]
    endpoint=((position==0)|(position+1==size))
    # 0 fixed, 1 binary only, 2 wider with one forbidden, 3 interior.
    tier=np.where(size==1,0,np.where(size==2,1,3-endpoint.astype('u1'))).astype('u1')
    return tier


def totals(tier):
    starts=len(tier)*(100-CUTS)//100
    # One pass over eligible positions, all later cuts are prefixes.
    good=np.flatnonzero(tier>0)
    free=np.searchsorted(good,starts)-FLAG
    require(int(free.min())>=0,'header')
    slots=tier[good[FLAG:]]
    wide=np.flatnonzero(slots>=2)
    large=np.searchsorted(wide,free)
    end=(slots[wide]==2).astype('u1')
    n2=(slots<3).astype('u1')
    right=np.searchsorted(np.flatnonzero(tier==3),starts)
    edge=free+FLAG-right
    full=np.bincount(tier,minlength=4)
    return starts,full,free,large,end,n2,right,edge


def profile(y,menus,debug=False):
    p=order(y)
    if debug:require(np.array_equal(p,reference(y)),'priority')
    t=schedule(y,p)
    starts,full,n,m,ban,allban,three,two=totals(t)
    k=SELECT-int(CUTS[0])
    small=np.stack([counts(allban[:n[k]]),counts(ban[:m[k]])])
    primary=dict(mixed=int(n[k]),separate=int(m[k]))
    prices=[]
    mode_list=[]
    for table in menus:
        ids=tags(table,ban[:m[0]])
        mode_list.append(ids)
        prices.append(PRICES[ids])
    prices.append(np.maximum(prices[1],prices[2]))
    # Prefix sum of complete groups, forward parities on the partial tail.
    z=np.array(prices)
    agg=np.cumsum(z,axis=1,dtype='i4')
    body=np.column_stack([np.zeros(4,dtype='i4'),agg])[:,m//BODY]+(m%BODY)+(n-m)
    require(np.all(body>=0) and np.all(body<=2*n),'rates')
    cuts=np.vstack([starts,three,two,n,m,body])
    return (cuts,full,small,np.array(mode_list),primary)
