"""External retrieval by text and frozen hidden states. No weight or hook is edited."""
from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.preprocessing import normalize
from desks import DESKS, key, inputs, features
from desk_text import fields, tokens
from field_data import states, coverage

ARMS=('text','boundary','neighbors','joint')
# Training-only hyperparameters. Fit and report each control.
CONFIG=((0.,0.),(.5,0.),(.5,1.),(0.,1.))


def gram(x):
    a=normalize(x)
    y=a@a.T
    return y.toarray() if hasattr(y,'toarray') else y


def lexical(x,n):
    vec=DictVectorizer()
    vec.fit(x[:n])
    z=vec.transform(x)
    k=gram(z)
    return k,len(vec.vocabulary_)


def geometry(x,n):
    z=np.asarray(x,dtype=np.float64)
    return gram(z-z[:n].mean(axis=0))


def decision(k,labels):
    cats=sorted(set(labels))
    n=len(labels)
    fixed=k[:n,:n]+np.eye(n)*.25
    coef=np.linalg.solve(fixed,np.equal.outer(labels,cats).astype(float))
    return cats,k[n:,:n]@coef,coef.nbytes


def metrics(k0,k1,k2):
    # Score the nearest vectors and a second-order kernel on the joint representation.
    total=(k0+k2)*.5
    return dict(text=k0,boundary=k1,neighbors=k2,joint=.65*total+.35*total**2)


def representations(records,n,hidden):
    groups=[hidden[r['case']] for r in records]
    title=[a[0] for a in groups]
    mean=[a[1:].mean(axis=0) for a in groups]
    title_text,w=lexical([features(r['text']) for r in records],n)
    a,b=geometry(title,n),geometry(mean,n)
    action=metrics(title_text,a,(a+b)*.5)
    k=sum(len(x)-1 for x in groups[:n])
    word_text,v=lexical([x for r in records for x in tokens(r,'*')],k)
    state=np.concatenate([m[1:] for m in groups])
    before=np.concatenate([np.r_[m[1:2],m[1:-1]] for m in groups])
    after=np.concatenate([np.r_[m[2:],m[0:1]] for m in groups])
    center=geometry(state,k)
    mixed=(.5*center+.15*geometry(before,k)+.15*geometry(after,k)
           +.1*geometry(state-before,k)+.1*geometry(after-state,k))
    return action,metrics(word_text,center,mixed),w,v


def dynamics(fit_rows,tags):
    # Add a score to a specific field only when its span opens. All seen fields remain possible.
    transition=Counter()
    counts=Counter()
    totals=Counter()
    global_fields=Counter()
    for r in fit_rows:
        for t,u in zip(['^']+r['tags'],r['tags']+['$'],strict=True):
            transition[t,u]+=1
            counts[t]+=1
            if u.startswith('B-'):
                counts[r['action'],u]+=1
                totals[r['action']]+=1
                global_fields[u]+=1
    def logp(t,u):
        return np.log((transition[t,u]+.2)/(counts[t]+.2*(len(tags)+1)))
    def field_bonus(y,a):
        if not y.startswith('B-'):return 0.
        return np.log((counts[a,y]+.2)/(totals[a]+.2*len(global_fields))*
                      (sum(global_fields.values())+.2*len(global_fields))/(global_fields[y]+.2))
    vocab=sorted(totals)
    perm={a:np.array([field_bonus(t,a) for t in tags]) for a in vocab}
    matrix=np.array([[logp(u,v) for v in tags] for u in tags])
    allowed=np.array([[not v.startswith('I-') or
                       (u!='O' and u[2:]==v[2:]) for v in tags] for u in tags])
    return matrix,allowed,np.array([logp('^',v) for v in tags]),np.array([logp(u,'$') for u in tags]),perm


def path(tags,dyn,scores,a,beta,alpha):
    m,keep,initial,final,bonus=dyn
    trans=np.where(keep,beta*m,-np.inf)
    opened=np.array([int(s.startswith('B-')) for s in tags])
    inside=np.array([s.startswith('I-') for s in tags])
    col=np.arange(len(tags))
    v=np.full((5,len(tags)),-np.inf)
    z=8*scores+alpha*bonus[a]
    v[opened,col]=np.where(inside,-np.inf,z[0]+beta*initial)
    trace=[]
    for values in z[1:]:
        out=v[:,:,None]+trans
        best=out.argmax(axis=1)
        u=out.max(axis=1)+values
        v=np.where(opened,np.roll(u,1,axis=0),u)
        v[0,opened>0]=-np.inf
        trace.append(best)
    v+=beta*final
    v[0]=-np.inf
    assert np.isfinite(v.max())
    n,c=np.unravel_index(v.argmax(),v.shape)
    answer=[tags[c]]
    for k in trace[::-1]:
        n-=opened[c]
        c=k[n,c]
        answer.append(tags[c])
    assert n==opened[c] and not inside[c]
    return answer[::-1]


def study(folder,hidden,rich):
    tasks=list(inputs(folder))
    ds=[d for d,f,v,test in tasks for _ in test]
    train=[r for d,f,v,test in tasks for r in (f+v if rich else f)]
    dev=[r for d,f,v,test in tasks for r in test]
    ref={r['case']:r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    for t in train:assert fields(t['text'].split(),t['tags'])==t['args']
    titles,spans,x,y=representations(train+dev,len(train),hidden)
    allrows=[]
    for arm in ARMS:
        cats,actions,ac=decision(titles[arm],[r['action'] for r in train])
        tags,pred,bc=decision(spans[arm],[t for r in train for t in r['tags']])
        dyn=dynamics(train,tags)
        p=0
        rows=[]
        for d,r,s in zip(ds,dev,actions,strict=True):
            target=ref[r['case']]
            a=max(DESKS[d].split(),key=lambda h:s[cats.index(h)])
            match=a==target['action']
            words=r['text'].split()
            results=[]
            for b,h in CONFIG:
                route=path(tags,dyn,pred[p:p+len(words)],a,b,h)
                args=fields(words,route)
                right=args==target['args']
                results.append((int(right),int(right and match),key([a,args])))
            p+=len(words)
            rows.append(dict(desk=d,case=key(r['case']),action=int(match),results=results))
        assert p==len(pred)
        allrows.append(dict(method=arm,records=rows,dual=ac+bc))
    return dict(fit=len(train),words=x,local=y,arms=allrows)


def main(folder,files):
    loaded=states(folder,files)
    data={'stored_bytes':sum(v.nbytes for v in loaded.values()),'support':coverage(folder),
          'results':[study(folder,loaded,rich) for rich in (False,True)]}
    print(json.dumps(data,sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
