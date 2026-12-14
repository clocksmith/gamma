"""Recount all row-capacity failures. No repairs or task scores."""
import oracle as o
import sys,hashlib,json,numpy as np
from collections import Counter


def scan():
    q=o.read('../narrow_merge/direct.json')
    tab,_=o.derive()
    out={}
    for site in o.SITES:
        stats=[]
        hist=Counter()
        h=hashlib.sha256()
        demand=space=0
        lengths=True
        for i in range(2304):
            buf=sys.stdin.buffer.read(6144)
            h.update(buf)
            raw=np.frombuffer(buf,'<u2')
            x=o.floats(raw).astype('d')
            e=int(np.ceil(np.log2(float(np.max(np.abs(x)))/24576)))
            o.need(o.LOW<=e<=o.HIGH and np.max(abs(x))<=1.,'domain')
            w=tab[e-o.LOW,raw]
            needed=int(w[:,0].sum())
            available=int(sum(abs(np.rint(x/2.**e))>=256))
            jobs=np.flatnonzero(w[:,0])
            bits=np.arange(15,dtype='u2')
            lengths &= int((bits<w[jobs,0][:,None]).sum())==needed
            hist[e]+=1
            stats.append([e,needed,available])
            demand+=needed
            space+=available
        o.need(h.hexdigest()==q['roots'][site] and lengths,'digest')
        bad=[i for i,(_,n,m) in enumerate(stats) if m<n]
        out[site]=dict(histogram=dict(hist),source=h.hexdigest(),bad=bad,
          deficit=sum(n-m for _,n,m in stats if m<n),min_spare=min(m-n for _,n,m in stats),
          demand=demand,space=space,rows=stats)
    o.need(not sys.stdin.buffer.read(1),'trailing')
    return out


if __name__=='__main__':print(json.dumps(scan(),sort_keys=True,separators=(',',':')))
