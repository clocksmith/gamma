"""Fit a segmentation model separately from a conditional name model.

The original fit split is the only source of annotations. The readout is an
external upper-cost check. No new activation capture or changes to the model.
"""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.special import log_softmax
from sklearn.linear_model import LogisticRegression
from threadpoolctl import threadpool_limits
import torch as t

from desks import DESKS,INPUT,key
from field_data import states
from read_grade import records
from ranges import spans, best

D={a:d for d,group in DESKS.items() for a in group.split()}


def split(folder,fold=3):
    dataset=json.loads((folder/'slot-inputs.json').read_bytes())
    assert key(dataset)==INPUT
    tr=[];ev=[]
    for name in D:
        records=sorted((r for r in dataset['fit'] if r['action']==name),
                       key=lambda r:key(['desks-v1',r['case']]))
        tr.extend([r for i,r in enumerate(records) if i//2!=fold])
        ev.extend(records[2*fold:2*fold+2])
    assert len(tr)==192 and len(ev)==64
    return tr,ev


def windows(rows,hidden,stats=None):
    groups=[hidden[r['case']] for r in rows]
    end=np.stack([z[0] for z in groups])
    words=np.concatenate([z[1:] for z in groups])
    lengths=np.array([len(z)-1 for z in groups])
    assert (lengths==[len(r['text'].split()) for r in rows]).all()
    idx=np.repeat(np.arange(len(rows)),lengths)
    if stats is None:stats=[x.mean(0,keepdims=True) for x in (end,words)]
    def unit(x):
        return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-6)
    end,words=unit(end-stats[0]),unit(words-stats[1])
    summary=unit(np.add.reduceat(words,np.cumsum(lengths)-lengths))
    start=np.arange(len(idx))==np.repeat(np.cumsum(lengths)-lengths,lengths)
    stop=np.arange(len(idx))==np.repeat(np.cumsum(lengths)-1,lengths)
    before=np.roll(words,1,axis=0)
    after=np.roll(words,-1,axis=0)
    before[start]=0
    after[stop]=0
    # Different inputs for the sentence choice, edge detection, and role.
    return (np.c_[end,summary]*.7071,
            np.c_[words,.45*before,.55*after,.5*unit(words-before),.5*unit(words-after),.25*end[idx]],
            words),stats


def positions(rows):
    word=[]
    edges=[]
    roles=[]
    for r in rows:
        code=['O']*len(r['tags'])
        for i,j,k in spans(r):
            if i==j:code[i]='S'
            else:code[i:j+1]=['B']+['I']*(j-i-1)+['E']
            edges.append((len(word)+i,len(word)+j))
            roles.append(k)
        word.extend(code)
    return word,np.asarray(edges),roles


def vectors(words,edges):
    i,j=edges.T
    sums=np.concatenate([np.zeros_like(words[:1]),words.cumsum(axis=0)])
    avg=(sums[j+1]-sums[i])/(j-i+1)[:,None]
    return np.c_[words[i],words[j],avg]


def classifier(x,targets):
    learner=LogisticRegression(C=24.,solver='lbfgs',max_iter=300,tol=1e-5)
    learner.fit(x,targets)
    assert max(learner.n_iter_)<learner.max_iter
    return learner


def binding(rows,roles,actions):
    data=np.zeros((len(actions),len(roles)))
    for r in rows:
        for role,_ in r['args']:data[actions.index(r['action']),roles.index(role)]+=1.
    # A novel action-role pair is possible. Back off to a smoothed shared role frequency.
    prior=(data.sum(0)+1)/(data.sum()+len(roles))
    return np.log((data+2*prior)/(data.sum(1,keepdims=True)+2)/prior)


def prepare(train,query,source):
    word,edges,roles=positions(train)
    (s,b,h),mu=windows(train,source)
    (S,B,H),_=windows(query,source,mu)
    a=classifier(s,[r['action'] for r in train])
    border=classifier(b,word)
    name=classifier(vectors(h,edges),roles)
    names=name.classes_.tolist()
    actions=a.classes_.tolist()
    assoc=binding(train,names,actions)
    sl=a.decision_function(S)
    bl=border.decision_function(B)
    term={x:i for i,x in enumerate(border.classes_)}
    nbytes=sum(x.nbytes for x in [assoc,*mu]+[z for m in [a,border,name] for z in [m.coef_,m.intercept_]])
    endpoint=0
    out=[]
    for r,logits in zip(query,sl,strict=True):
        units=r['text'].split()
        n=len(units)
        i,j=np.triu_indices(n)
        score=bl[endpoint:endpoint+n]
        def margin(label):return score[:,term[label]]-score[:,term['O']]
        cum=np.r_[0.,np.cumsum(margin('I'))]
        edge=np.where(i==j,margin('S')[i],margin('B')[i]+margin('E')[j]+cum[j]-cum[i+1])
        role=name.decision_function(vectors(H,np.c_[i,j]+endpoint))
        out.append((units,i,j,logits,edge,role))
        endpoint+=n
    assert endpoint==len(bl)
    return out,(names,actions,assoc),nbytes


def infer(item,header,domain,settings,provided=None):
    names,actions,prior=header
    weight,shift,power=settings
    words,i,j,sentence,edge,role=item
    titles=DESKS[domain].split() if provided is None else [provided]
    indices=[actions.index(k) for k in titles]
    # Maximize the joint density of a well-formed BIOES parse and its labels.
    # Role likelihood is normalized separately for each action and each span.
    z=role[None,:,:]+weight*prior[indices,None,:]
    tags=np.argmax(z,axis=-1)
    v=log_softmax(z,axis=-1).max(-1)
    n=len(words)
    score=np.full((len(indices),n,n),-1e7)
    classes=np.zeros_like(score,dtype=np.int32)
    classes[:,i,j]=tags
    score[:,i,j]=edge+shift+power*v
    _,a,result=best(sentence[indices].tolist(),score.tolist(),classes.tolist(),[0.]*4,n)
    return [titles[a],[[names[k],' '.join(words[l:u+1])] for l,u,k in result]]


def profiles(folder,capture,study):
    late=states(folder,capture)
    return {6:records(late,capture,study,6),48:late}


def alternatives(progs):
    (left,h,_),(right,g,_)=progs.values()
    assert h[0]==g[0] and h[1]==g[1] and (h[2]==g[2]).all()
    assert len(left)==len(right)
    yield 'early',left
    yield 'late',right
    yield 'split',[(a[0],a[1],a[2],b[3],a[4],(a[5]+b[5])/2) for a,b in zip(left,right)]


def validate(folder,capture,study):
    train,test=split(folder)
    progs={d:prepare(train,test,x) for d,x in profiles(folder,capture,study).items()}
    header=progs[6][1]
    answers=[]
    for family,data in alternatives(progs):
        for w in [0.,.5,1.,2.]:
            for shift in [-1.,0.,1.,2.]:
                for power in [0.,.5]:
                    vals=0;count=0;act=0;fields=0;hits=0
                    for r,item in zip(test,data,strict=True):
                        a,pairs=infer(item,header,D[r['action']],(w,shift,power))
                        correct=a==r['action']
                        exact=pairs==r['args']
                        act+=correct
                        count+=len(pairs)==len(r['args'])
                        vals+=[v for k,v in pairs]==[v for k,v in r['args']]
                        fields+=exact
                        hits+=exact and correct
                    answers.append([family,w,shift,power,hits,act,count,vals,fields])
    return answers


if __name__=='__main__':
    t.set_num_threads(1)
    with threadpool_limits(limits=1):
        print(json.dumps(validate(*map(Path,sys.argv[1:]))))
