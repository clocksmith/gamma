"""Recheck the joint score file via direct Hadamard products and pairwise margins."""
from __future__ import annotations
import math,sys
from pathlib import Path
from judge_service import read,require,unpack

F=((-1,-1,1),(-1,1,-1),(1,-1,-1),(1,1,1))


def coefs(z):
    return [math.fsum(k[i]*v for k,v in zip(F,z,strict=True))*.25 for i in range(3)]


def pick(z):
    return max(range(4),key=z.__getitem__)


def spread(z):
    return max(a-b for a in z for b in z)


def verify(gold,o,a,b,g,item):
    target=F[gold]
    prior,first,second=map(coefs,(o,a,b))
    predicted=[u+v-w for u,v,w in zip(a,b,o,strict=True)]
    new=coefs(predicted)
    rest=[u-v for u,v in zip(g,predicted,strict=True)]
    flat=[x*new[0]+y*new[1] for x,y,_ in F]
    top=pick(predicted)
    slack=min(predicted[top]-x for j,x in enumerate(predicted) if top!=j)
    e=spread(rest)
    penalty=e
    for t,after in enumerate([a,b]):
        penalty+=spread([after[j]-.5*o[j]-1.5*F[j][t]*target[t] for j in range(4)])
    expected=dict(letters=2*(pick(a)//2)+pick(b)%2,bits=2*int(first[0]>0)+int(second[1]>0),
                  additive=top,without=pick(flat),stack=pick(g))
    require(gold==item['gold'] and item['decision']==expected,'match')
    require(item['stable']==(e<slack) and item['solved']==(penalty<3),'classification')
    require(not item['stable'] or pick(g)==top,'false certificate')
    require(not item['solved'] or pick(g)==gold,'false solution')
    require(all(abs(item[k]-v)<1e-9 for k,v in zip(('gap','spread','charged'),(slack,e,penalty))),'slack')
    nuisance=[abs(m[j]-prior[j]) for m,j in [(first,1),(second,0),(first,2),(second,2)]]
    require(all(abs(x-y)<1e-9 for x,y in zip(nuisance,item['nuisance'],strict=True)),'other bit')
    return expected


def check(assets,base,folder,verdict):
    rows=read(Path(assets)/'manifest12.json')['parts']
    prior=read(Path(base)/'base.json')['dev']
    answers=read(verdict)
    require(bool(answers),'missing joint predictions')
    for name,obs in answers.items():
        u,v=name.rsplit('-',1)
        def get(which):
            z=read(Path(folder)/(u+'-'+which+'.json'))['dev']
            unpack(rows,z)
            return z['scores']
        review=[verify(tag['gold'],o,a,b,h,r) for tag,o,a,b,h,r in
                zip(rows['dev'],prior['scores'],get('channel'),get('state'),get(v),obs['rows'],strict=True)]
        for key,x in obs['total'].items():
            require(sum(r[key]==tag["gold"] for r,tag in zip(review,rows['dev']))==x,'count')
        for a in ('stable','solved'):
            require(obs[a]==sum(r[a] for r in obs['rows']),'certificate count')
        for key,t in obs['transitions'].items():
            p,q=key.split('_')
            for event,k1,k2 in [('gained',q,p),('lost',p,q)]:
                require([i for i,r in enumerate(review) if r[k1]==rows['dev'][i]['gold']!=r[k2]]==t[event],'change')
        print(name,obs["total"],'unchanged certified',obs['stable'],'joint certified',obs['solved'])


if __name__=='__main__':check(*sys.argv[1:])
