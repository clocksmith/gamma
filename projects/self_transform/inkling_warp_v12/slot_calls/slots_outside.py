"""Four classifiers with three decoding rules. Unrestricted capacity, no fine tuning."""
import json,sys,time,itertools
from pathlib import Path
from collections import defaultdict
import numpy as np
import slot_words as sw
from slot_data import digest,need,load,pin,answer,rep,TK

clock=time.perf_counter
POLICIES=('free','one','typed')


def mandatory(scores,labels,history,legal=None):
    """Return a highest scoring nonempty annotation. States track whether a span began."""
    n=len(labels)
    need(scores.ndim==2 and scores.shape[1]==n and len(scores)>0,'shape')
    valid=np.array([s=='O' or legal is None or s[2:] in legal for s in labels])
    blank=labels.index('O')
    state=np.full((2,n),-np.inf)
    take=history[n]*.5+scores[0]
    state[0,blank]=take[blank]
    state[1,valid]=take[valid]
    state[1,blank]=-np.inf
    back=[]
    for row in scores[1:]:
        # If we transition into O, we must already have seen a span.
        single=state[0,blank]+history[blank]*.5
        single[blank]=-np.inf
        both=state[1,:,None]+.5*history[:n]
        choices=np.vstack([both,single])
        state[1]=choices.max(axis=0)+row
        state[1,~valid]=-np.inf
        state[0,blank]+=history[blank,blank]*.5+row[blank]
        back.append(choices.argmax(axis=0))
    need(np.isfinite(state[1].max()),'no span')
    best=float(state[1].max())
    end=state[1].argmax()
    ids=[end]
    for parent in reversed(back):
        if end!=n:end=parent[end]
        ids.append(blank if end==n else end)
    return [labels[q] for q in reversed(ids)],best


def realize(tags,text,action):
    ans=[]
    for tag,word in zip(tags,text.split(),strict=True):
        if tag=='O':continue
        if tag[:2]=='B-':ans.append([tag[2:],word])
        else:
            need(ans and ans[-1][0]==tag[2:],'continuation')
            ans[-1][1]+=' '+word
    need(ans,'at least one span')
    return answer(action,ans)


def viterbi_test():
    labels=['O','B-a','I-a','B-b','I-b']
    rng=np.random.default_rng(98342)
    h=sw.history(labels,[dict(tags=labels)])
    for length in range(1,6):
        for trial in range(5):
            z=rng.normal(size=(length,len(labels)))
            if trial==0:z[:,0]+=99.
            for allowed in (None,{'a'},{'b'}):
                tags,path_score=mandatory(z,labels,h,allowed)
                truth=-np.inf
                for path in itertools.product(range(len(labels)),repeat=length):
                    if not any(path):continue
                    if allowed and any(v!=0 and labels[v][2:] not in allowed for v in path):continue
                    v=sum(z[i,j]+.5*h[path[i-1] if i else -1,j] for i,j in enumerate(path))
                    truth=max(truth,v)
                ids=[labels.index(q) for q in tags]
                recovered=sum(z[i,j]+.5*h[ids[i-1] if i else -1,j] for i,j in enumerate(ids))
                need(abs(truth-path_score)<1e-9 and abs(truth-recovered)<1e-9 and any(ids),'Viterbi')
    return 75


def align(path,data):
    meta=json.loads((path/'features.json').read_bytes())
    need(meta['inputs']==pin(data) and meta['start']==meta['end'],'cache source')
    source=np.memmap(path/'features.f32',mode='r',dtype='<f4')
    at=0
    output={}
    for order in ('fit','dev'):
        mark=meta['batches'][order]
        height,width=mark['shape']
        need(width==2304 and height==sum(1+len(z['text'].split()) for z in data[order]),'rows')
        rows=source[at:at+height*width].reshape(height,width)
        need(digest(memoryview(rows).cast('B'))==mark['sha'],'cache bytes')
        at+=height*width
        root=[]
        words=[]
        j=0
        for z in data[order]:
            count=len(z['text'].split())
            need(len(mark['calls'][z['case']])==count,'word length')
            root.append(rows[j]);words.append(rows[j+1:j+1+count]);j+=count+1
        output[order]=(np.array(root,dtype=np.float64),words)
    need(at==source.size,'cache size')
    return output,meta


def windows(rows,mean):
    def one(mat):
        a=mat.astype('f8')-mean
        a*=3./np.maximum(1e-15,np.linalg.norm(a,axis=1,keepdims=True))
        t=np.vstack([a[:1]*0,a,a[:1]*0])
        return np.column_stack([t[:-2],t[1:-1],t[2:]])
    return np.vstack(list(map(one,rows)))


def bio(train,features):
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    vec=DictVectorizer()
    def features_for(all_text,all_acts,fit):
        return (vec.fit_transform if fit else vec.transform)(
           v for x,a in zip(all_text,all_acts,strict=True) for v in sw.lexemes(x,a))
    x=features_for([r['text'] for r in train],[r['action'] for r in train],True)
    y=[t for r in train for t in r['tags']]
    fit=x
    if features is not None:
        # Optimize the same L2 logistic regression on a thin orthogonal basis
        # of the examples. Transform the solution back into the input space.
        gram=(x@x.T).toarray()+features@features.T
        values,u=np.linalg.eigh(gram)
        need(float(values.min())>-1.e-7,'gram')
        active=values>values[-1]*1.e-13
        root=np.sqrt(values[active])[None,:]
        fit=u[:,active]*root
    net=LogisticRegression(C=4,max_iter=550,tol=1e-5,solver='lbfgs')
    net.fit(fit,y)
    rounds=int(max(net.n_iter_))
    need(rounds<550,'tagger convergence')
    labels=list(net.classes_)
    markov=sw.history(labels,train)
    if features is not None:
        alpha=(u[:,active]/root)@net.coef_.T
        lw=x.T@alpha
        dw=features.T@alpha
        err=float(np.max(abs(x@lw+features@dw-fit@net.coef_.T)))
        need(err<1e-6,'inversion')
    else:
        lw=net.coef_.T
        dw=None
        err=0.
    meta=dict(terms=len(rep(vec.feature_names_).encode()),coef=lw.nbytes+net.intercept_.nbytes,
              extra=0 if dw is None else dw.nbytes,transition=markov.nbytes,classes=len(rep(labels).encode()))
    allowed=defaultdict(set)
    for t in train:allowed[t['action']].update(k for k,v in t['args'])
    costs=dict(bytes=meta,rounds=rounds,discrepancy=err)
    def emit(texts,actions,extra,mode):
        logits=features_for(texts,actions,False)@lw+net.intercept_
        if dw is not None:logits+=extra@dw
        index=0
        replies=[]
        for text,action in zip(texts,actions,strict=True):
            length=len(text.split())
            v=logits[index:index+length]
            index+=length
            if mode=='free':pred=sw.emit(text,action,v,labels,markov)
            else:
                tags,_=mandatory(v,labels,markov,allowed[action] if mode=='typed' else None)
                pred=realize(tags,text,action)
            replies.append(pred)
        need(len(logits)==index,'items')
        return replies
    costs['schema_bytes']=len(rep({k:sorted(v) for k,v in allowed.items()}).encode())
    return emit,costs


def main(staged,layout,tokenizer,folder,cache):
    import sklearn
    from tokenizers import Tokenizer
    need(viterbi_test()==75,'decoder')
    need(digest(Path(tokenizer).read_bytes())==TK,'tokenizer')
    tok=Tokenizer.from_file(tokenizer)
    data=load(staged,layout)
    begin=clock()
    ft,receipt=align(Path(cache),data)
    loaded=clock()-begin
    train=data['fit']
    texts=[r['text'] for r in data['dev']]
    actions={}
    fields={}
    begin=clock()
    act,meta=sw.weights(train)
    learn=clock()-begin
    begin=clock()
    pred=act(texts)
    actions['words']=(pred,dict(learn=learn,inference=clock()-begin,bytes=meta))
    x,y=ft['fit'],ft['dev']
    begin=clock()
    coeff,offset,order=sw.solve(x[0],train)
    learn=clock()-begin
    begin=clock()
    pred=sw.classify(y[0],coeff,offset,order)
    actions['features']=(pred,dict(learn=learn,inference=clock()-begin,
                bytes=dict(coef=coeff.nbytes,offset=offset.nbytes,classes=len(rep(order).encode()))))
    begin=clock()
    word,meta=bio(train,None)
    fields['words']=(word,None,dict(**meta,learn=clock()-begin,windows=0.))
    begin=clock()
    mean=np.vstack(x[1]).astype('f8').mean(axis=0)
    extra=windows(x[1],mean)
    model,meta=bio(train,extra)
    meta['bytes']['mean']=mean.nbytes
    learned=clock()-begin
    begin=clock()
    dev=windows(y[1],mean)
    fields['features']=(model,dev,dict(**meta,learn=learned,windows=clock()-begin))
    for mode in POLICIES:
        for a,(pred,r) in actions.items():
            for b,(call,value,s) in fields.items():
                begin=clock()
                result=call(texts,pred,value,mode)
                name=a+'-'+b+'-'+mode
                elapsed=clock()-begin
                outside=dict(action=r,tagger=s,generate=elapsed,seconds=elapsed+r['inference']+s['windows'],
                      bytes=sum(r['bytes'].values())+sum(s['bytes'].values())+(s['schema_bytes'] if mode=='typed' else 0),
                      extraction=0 if a==b=='words' else receipt['elapsed'],load=0 if a==b=='words' else loaded,
                      version=sklearn.__version__)
                sw.save(data,result,tok,Path(folder),name,outside)
                print(name,flush=True)


if __name__=='__main__':main(*sys.argv[1:])
