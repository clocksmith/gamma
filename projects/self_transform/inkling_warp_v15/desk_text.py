"""Route by text and extract typed contiguous spans under the same domain information."""
from collections import Counter
import json
import math
from pathlib import Path
import sys
import numpy as np
import sklearn
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import normalize

from desks import DESKS,inputs,features,key


def lexical(words,i,name):
    def at(t):return words[t] if 0<=t<len(words) else ('<' if t<0 else '>')
    a=words[i]
    row=Counter([f'{j}={at(i+j)}' for j in range(-2,3)])
    row.update(['act='+name,'word='+a,'left='+at(i-1)+' '+a,'right='+a+' '+at(i+1),
                'start='+str(i==0),'end='+str(i+1==len(words)),name+'/'+at(i-1)+'_',
                name+'/_'+at(i+1),name+'/'+a])
    for t in range(2,min(len(a),5)+1):
        row['prefix='+a[:t]]+=1
        row['suffix='+a[-t:]]+=1
    return row


def fit(rows,labels):
    vec=DictVectorizer()
    X=vec.fit_transform(rows)
    clf=LogisticRegression(C=16,max_iter=600,tol=1.e-6,solver='lbfgs')
    clf.fit(normalize(X),labels)
    assert max(clf.n_iter_)<clf.max_iter
    def predict(batch):
        z=clf.predict_log_proba(normalize(vec.transform(batch)))
        return [dict(zip(clf.classes_,v,strict=True)) for v in z]
    return predict,clf.coef_.nbytes+clf.intercept_.nbytes


def tokens(row,name):
    x=row['text'].split()
    return [lexical(x,i,name) for i in range(len(x))]


def best(tags,trans,scale,permitted):
    # All valid BIO paths. No empty calls. Transition counts come only from fitting.
    states={(0,'^'):(0,())}
    for p in tags:
        nxt={}
        for (n,old),(v,path) in states.items():
            d=trans[old]
            den=sum(d.values())+.2*(len(p)+1)
            for y,s in p.items():
                if y!='O' and permitted is not None and y[2:] not in permitted:continue
                if y.startswith('I-') and (old in ('O','^') or old[2:]!=y[2:]):continue
                j=n+int(y.startswith('B-'))
                if j>4:continue
                q=(j,y)
                w=v+s+scale*math.log((d[y]+.2)/den)
                if q not in nxt or w>nxt[q][0]:nxt[q]=(w,path+(y,))
        states=nxt
    return max((v+scale*math.log((trans[y]['$']+.2)/(sum(trans[y].values())+.2*(len(p)+1))),t)
               for (n,y),(v,t) in states.items() if 1<=n<=4)[1]


def fields(words,tags):
    out=[]
    for x,t in zip(words,tags,strict=True):
        if t=='O':continue
        if t[0]=='B':out.append([t[2:],x])
        else:
            assert out[-1][0]==t[2:]
            out[-1][1]+=' '+x
    return out


def evaluate(folder,rich):
    import collections
    tasks=list(inputs(folder))
    f=[r for _,train,val,dev in tasks for r in (train+val if rich else train)]
    assert len(f)==(256 if rich else 192)
    g={x['case']:x for x in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    marks=collections.defaultdict(set)
    tr=collections.defaultdict(Counter)
    for r in f:
        assert fields(r['text'].split(),r['tags'])==r['args']
        for n,v in r['args']:marks[r['action']].add(n)
        for a,b in zip(['^']+r['tags'],r['tags']+['$'],strict=True):tr[a][b]+=1
    action,na=fit([features(r['text']) for r in f],[r['action'] for r in f])
    bio,nb=fit([v for r in f for v in tokens(r,r['action'])],[t for r in f for t in r['tags']])
    queries=[r for _,train,val,dev in tasks for r in dev]
    titles=action([features(r['text']) for r in queries])
    allowed=[name for name,train,val,dev in tasks for r in dev]
    select=[max(DESKS[d].split(),key=t.get) for t,d in zip(titles,allowed,strict=True)]
    predictions=iter(bio([v for r,name in zip(queries,select,strict=True) for v in tokens(r,name)]))
    results=[]
    for d,r,a in zip(allowed,queries,select,strict=True):
        w=r['text'].split()
        path=[next(predictions) for x in w]
        label=g[r['case']]
        hit=int(a==label['action'])
        record=dict(desk=d,id=key(r['case']),action=hit)
        for rule,h,l in [('free',None,0.),('path',None,.5),('typed',marks[a],.5)]:
            args=fields(w,best(path,tr,l,h))
            record[rule]=int(hit and args==label['args'])
            record[rule+'_fields']=int(args==label['args'])
        results.append(record)
    assert next(predictions,None) is None
    return dict(fit=len(f),matrix_bytes=na+nb,outputs=results)


if __name__=='__main__':
    print(json.dumps(dict(version=[np.__version__,sklearn.__version__],
                          rows=[evaluate(Path(sys.argv[1]),r) for r in (False,True)]),
                     sort_keys=True,indent=1))
