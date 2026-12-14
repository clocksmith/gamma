"""An external classifier with a separate field predictor and a literal call generator."""
from __future__ import annotations
import numpy as np
import json,math,sys,re,time
from pathlib import Path
from collections import Counter
from slot_data import answer,pin,load,need,rep,digest,LIMIT,STOP,TK


def weights(rows):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    import scipy.sparse as sp
    v=[TfidfVectorizer(analyzer='word',ngram_range=(1,2),stop_words='english'),
       TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5))]
    def features(texts,fit):
        return normalize(sp.hstack([(u.fit_transform if fit else u.transform)(texts) for u in v],format='csr'))
    x=features([q['text'] for q in rows],True).toarray()
    coeff,scale,y=solve(x,rows)
    def predict(texts):return classify(features(texts,False),coeff,scale,y)
    cost=dict(features=sum(len(rep(u.get_feature_names_out().tolist()).encode())+u.idf_.nbytes for u in v),
              weights=coeff.nbytes+scale.nbytes,actions=len(rep(y).encode()))
    return predict,cost


def solve(x,rows):
    y=sorted({q['action'] for q in rows})
    need(len(y)==32 and len(rows)==256 and len(x)==len(rows),'labels')
    means=x.mean(0)
    z=x-means
    t=np.eye(len(y))[[y.index(q['action']) for q in rows]]-1/len(y)
    ridge=.1*float(np.mean(np.sum(x*x,axis=1)))
    w=z.T@np.linalg.solve(z@z.T+ridge*np.eye(len(x)),t)
    return w,means@w,y


def classify(x,w,b,y):
    return [y[j] for j in np.asarray(x@w-b).argmax(1)]


def lexemes(text,action):
    seq=text.split()
    padded=['<s>','<s>']+seq+['</s>','</s>']
    out=[]
    for i,word in enumerate(seq):
        a,b,c,d,e=padded[i:i+5]
        out.append(dict(w=c,w2l=a,wl=b,wr=d,w2r=e,left=b+' '+c,right=c+' '+d,
            wshape=re.sub(r'[a-z]+','a',re.sub(r'[0-9]+','0',c)),pre=c[:3],post=c[-3:],
            scenario=action.split('_')[0],action=action,location='first' if i==0 else 'last' if i+1==len(seq) else 'mid',
            role=action+' '+word,actl=action+' '+b,actr=action+' '+d,
            begin=1/(1+i),end=1/(len(seq)-i)))
    return out


def history(classes,rows):
    # Last row is the initial state. Invalid continuations have zero probability.
    c=len(classes)
    counts=np.full((c+1,c),.08)
    for line in rows:
        last=c
        for tag in line['tags']:
            j=classes.index(tag);counts[last,j]+=1.;last=j
    for j,t in enumerate(classes):
        if t.startswith('I-'):
            for i,s in enumerate(classes+['START']):
                if s not in (t,'B-'+t[2:]):counts[i,j]=0.
    with np.errstate(divide='ignore'):return np.log(counts/counts.sum(1)[:,None])


def emit(text,action,score,classes,hist):
    w=text.split()
    n=len(classes)
    need(score.shape==(len(w),n),'word features')
    dp=score[0]+.5*hist[n]
    back=[]
    for row in score[1:]:
        q=dp[:,None]+.5*hist[:n]
        back.append(q.argmax(0))
        dp=row+q.max(0)
    need(np.isfinite(dp.max()),'no path')
    last=int(dp.argmax())
    path=[classes[last]]
    for parent in reversed(back):
        last=int(parent[last]);path.append(classes[last])
    terms=[]
    for term,tag in zip(w,reversed(path),strict=True):
        if tag=='O':continue
        if tag.startswith('B-'):terms.append([tag[2:],term])
        else:
            need(terms and terms[-1][0]==tag[2:],'path')
            terms[-1][1]+=' '+term
    return answer(action,terms)


def field_model(train,continuous=None):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    import scipy.sparse as sp
    vec=DictVectorizer()
    def features(texts,actions,fit):
        return (vec.fit_transform if fit else vec.transform)(
            f for a,w in zip(actions,texts,strict=True) for f in lexemes(w,a))
    texts=[q['text'] for q in train]
    y=[u for q in train for u in q['tags']]
    x=features(texts,[q['action'] for q in train],True)
    if continuous is not None:
        need(continuous.shape[0]==len(y),'field features')
        x=sp.hstack([x,continuous],format='csr')
    net=LogisticRegression(C=4,max_iter=550,tol=1e-5,solver='lbfgs')
    net.fit(x,y)
    need(int(max(net.n_iter_))<550,'convergence')
    classes=list(net.classes_)
    trans=history(classes,train)
    def predict(words,act,extra=None):
        v=features(words,act,False)
        if continuous is not None:
            need(extra is not None and extra.shape[0]==v.shape[0],'feature mismatch')
            v=sp.hstack([v,extra],format='csr')
        scores=net.decision_function(v)
        results=[]
        i=0
        for w,a in zip(words,act,strict=True):
            n=len(w.split())
            results.append(emit(w,a,scores[i:i+n],classes,trans))
            i+=n
        need(i==len(scores),'coverage')
        return results
    bio=rep(classes)
    stats=dict(columns=x.shape[1],tags=len(classes),rounds=int(max(net.n_iter_)),rows=len(y))
    cost=dict(terms=len(rep(vec.feature_names_).encode()),coef=net.coef_.nbytes+net.intercept_.nbytes,
              transition=trans.nbytes,classes=len(bio.encode()))
    return predict,cost,stats


def save(data,outputs,tok,path,arm,info):
    ids=[]
    for r,k in zip(data['dev'],outputs,strict=True):
        tokens=tok.encode(k,add_special_tokens=False).ids
        need(tok.decode(tokens,skip_special_tokens=False)==k,'literal generation')
        ids.append((r['case'],(tokens+[STOP])[:LIMIT]))
    blob=dict(ids)
    raw=rep(blob).encode()
    with (path/(arm+'.private')).open('xb') as f:f.write(raw)
    note=dict(**info,sha=digest(raw),name=arm,rows=len(blob),tokens=sum(map(len,blob.values())))
    with (path/(arm+'.json')).open('x') as f:json.dump(note,f,indent=1,sort_keys=True);f.write('\n')


def run(data,tok,path):
    import sklearn
    begin=time.perf_counter()
    act,cost=weights(data['fit'])
    tag,decode,settings=field_model(data['fit'])
    middle=time.perf_counter()
    texts=[r['text'] for r in data['dev']]
    result=tag(texts,act(texts))
    end=time.perf_counter()
    save(data,result,tok,path,'words-words',dict(actions=cost,fields=decode,settings=settings,
         learn=middle-begin,inference=end-middle,version=sklearn.__version__,inputs=pin(data)))


if __name__=='__main__':
    from tokenizers import Tokenizer
    file,layout,tokenizer,out=sys.argv[1:]
    need(digest(Path(tokenizer).read_bytes())==TK,'tokenizer')
    run(load(file,layout),Tokenizer.from_file(tokenizer),Path(out))
