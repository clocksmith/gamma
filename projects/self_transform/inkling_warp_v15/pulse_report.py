"""Recount finite cancellation and estimate linearized room inside the balanced plane."""
import json
import math
from recount import RAW,require,base,logits

PROGRAMS=('first','second','third','difference','curve')


def dot(g,x,y):
    return sum(g[i][j]*a*b for i,a in enumerate(x) for j,b in enumerate(y))


def norm(v):
    q=math.sqrt(sum(t*t for t in v))
    return [x/q for x in v]


def report():
    events=list(map(json.loads,(RAW/'pulse01.jsonl').read_text().splitlines()))
    def one(kind,**kw):
        x,=[e for e in events if e['event']==kind and all(e[k]==v for k,v in kw.items())]
        return x
    end=one('complete')
    require(end['count']==10 and end['seconds']<3600 and end['peak_kib']<52*2**20,'budget')
    require(one('runtime')['threads']==6 and not one('runtime')['cuda'],'cpu')
    z=one('zero')
    require(one('open')['model']==base and z['hashes'][0]==logits and z['norm']>0 and
            (z['slots'],z['messages'])==(144,72),'baseline')
    require(one('repeat')['hashes']==one('response',arm='query',mode='curve')['logits'],'repeat')
    print('# Balanced pulses in the actual four-gate loop\n')
    print('| Direction | Inputs | First RMS | Second RMS | Third RMS | Difference / singles | Curve / singles | Best linear balanced / singles |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    pooled={q:[0.]*5 for q in ('facts','coding')}
    for a in ('query','isotropic'):
        u=one('restored',arm=a)
        require(u['sha']==logits and u['model']==base,'recovery')
        for k,r in [('facts',slice(15)),('coding',slice(15,None))]:
            g=one('geometry',arm=a,scope=k)['gram']
            variances=[]
            for i,p in enumerate(PROGRAMS):
                per=one('response',arm=a,mode=p)['energy']
                require(len(per)==31 and math.isclose(sum(per[r])/len(per[r]),g[i][i],rel_tol=1e-8),'reduction')
                variances.append(g[i][i])
                pooled[k][i]+=g[i][i]
            h=(variances[0]+variances[2])/2
            x,y=map(norm,([1,-1,0],[1,1,-2]))
            xx,xy,yy=dot(g,x,x),dot(g,x,y),dot(g,y,y)
            radius=math.hypot(xx-yy,2*xy)
            minimum=math.sqrt(max(0,(xx+yy-radius)/2)/h)
            vals=[math.sqrt(v if i<3 else v/h) for i,v in enumerate(variances)]
            print(f'| {a} | {k} | '+' | '.join(f'{v:.5f}' for v in [*vals,minimum])+' |')
    print('\n| Balanced schedule | Factual ratio | Coding ratio | Screen |')
    print('|---|---:|---:|---|')
    for i,k in enumerate(PROGRAMS[3:],3):
        f,c=[math.sqrt(2*v[i]/(v[0]+v[2])) for v in pooled.values()]
        flag='keep' if f<=.2 and c>=.5 else 'retire' if f>.5 else 'unqualified'
        print(f'| {k} | {f:.5f} | {c:.5f} | {flag} |')
    print(f"\nFinite injection norm {z['norm']:.6g}. Full grid {end['seconds']:.1f} seconds. "
          f"Peak {end['peak_kib']:,} KiB. No fitting.")


if __name__=='__main__':
    report()
