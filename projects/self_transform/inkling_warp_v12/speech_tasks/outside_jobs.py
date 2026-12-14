"""Separate outside generators. No backbone, development answers or reserved items."""
import json,sys,time,platform,resource,hashlib
from pathlib import Path
from build_jobs import CONTRACT,canonical,sha,need,pin,write,STOP,LIMIT,TK
from schedule_jobs import read

HERE=Path(__file__).resolve().parent
tick=time.perf_counter


def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        tail=[i]
        for j,y in enumerate(b):
            tail.append(min(row[j]+int(x!=y),tail[j]+1,row[j+1]+1))
        row=tail
    return row[-1]


def nearest(fit,queries,task):
    def seq(s):
        s=s.casefold()
        return s if task=='phones' else s.split()
    start=tick()
    train=[(seq(v['text']),v['case'],v['target']) for v in fit]
    prepared=tick()
    output={}
    for item in queries:
        x=seq(item['text'])
        output[item['case']]=min((distance(x,z),k,answer) for z,k,answer in train)[-1]
    spent=tick()-prepared
    return output,dict(setup_s=prepared-start,generate_s=spent,
           serialized_examples=len(canonical(train).encode()),metric='unit-edit-distance')


def features(text):
    words=text.split()
    lower=['<b>',*map(str.casefold,words),'<e>']
    for i,tok in enumerate(words,1):
        w=lower[i]
        f={'token':w,'next':lower[i+1],'last':lower[i-1],
           'upper':tok.isupper(),'title':tok.istitle(),'letters':tok.isalpha(),
           'adjacent':lower[i-1]+'|'+lower[i+1],
           'middle':1<i<len(words),'first':i==1,'end':i==len(words)}
        for j in (1,2,3,4):
            if j<=len(w):f['s'+str(j)]=w[-j:]
        for j in (1,2):
            if j<=len(w):f['p'+str(j)]=w[:j]
        yield f


def best(logits,transitions):
    """Maximize token scores plus smoothed tag-bigram scores including START and END."""
    import numpy as np
    n,k=logits.shape
    need(n and transitions.shape==(k+1,k+1),'transition shape')
    ids=np.arange(k)
    score=transitions[k,:k]+logits[0]
    back=[]
    for row in logits[1:]:
        pairs=score[:,None]+transitions[:k,:k]
        parents=pairs.argmax(axis=0)
        score=row+pairs[parents,ids]
        back.append(parents)
    path=[int((score+transitions[:k,k]).argmax())]
    for parents in reversed(back):path.append(int(parents[path[-1]]))
    return path[::-1]


def tagger(fit,queries):
    import numpy as np,sklearn
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LogisticRegression
    start=tick()
    sentences=[r['target'].split() for r in fit]
    labels=[v for sent in sentences for v in sent]
    lex=DictVectorizer()
    x=lex.fit_transform([v for row in fit for v in features(row['text'])])
    model=LogisticRegression(C=2,solver='lbfgs',max_iter=500,tol=1e-7,random_state=0).fit(x,labels)
    names=list(model.classes_)
    k=len(names)
    need(k>2 and model.n_iter_.max()<500,'fit failed')
    counts=np.full((k+1,k+1),0.25)
    for s in sentences:
        p=[k]+[names.index(name) for name in s]+[k]
        for a,b in zip(p,p[1:]):counts[a,b]+=1
    trans=np.log(counts/counts.sum(1,keepdims=True))
    stage=tick()
    dims=dict(fit_s=stage-start,coef_bytes=model.coef_.nbytes+model.intercept_.nbytes,
              vocab_json=len(canonical([lex.feature_names_,names]).encode()),features=x.shape[1],tokens=x.shape[0],
              classes=k,sklearn=sklearn.__version__,iterations=int(model.n_iter_.max()))
    for tag in ('single','chain'):
        t0=tick()
        answers={}
        for q in queries:
            scores=model.decision_function(lex.transform(list(features(q['text']))))
            path=best(scores,trans) if tag=='chain' else scores.argmax(1)
            answers[q['case']]=' '.join(names[i] for i in path)
        yield tag,answers,dict(**dims,generate_s=tick()-t0,transition_bytes=trans.nbytes if tag=='chain' else 0)


def save(out,task,arm,queries,replies,meta,tok):
    need(set(replies)=={v['case'] for v in queries},'tasks')
    results={}
    for k,s in replies.items():
        ids=tok.encode(s).ids
        need(tok.decode(ids,skip_special_tokens=False)==s and STOP not in ids and len(ids)<LIMIT,'surface')
        results[k]=[*ids,STOP]
    raw=canonical(results).encode()
    with (out/(arm+'.private')).open('xb') as f:f.write(raw)
    report=dict(task=task,arm=arm,sha=sha(raw),n=len(results),tokens=sum(map(len,results.values())),
                meta=meta,processor=platform.machine(),maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                maxrss_units='B' if sys.platform=='darwin' else 'KiB')
    write(out/(arm+'.json'),report)
    print(task,arm,report['sha'])


def main(root,tokenizer,out):
    from tokenizers import Tokenizer
    need(sha(tokenizer.read_bytes())==TK,'tokenizer')
    tok=Tokenizer.from_file(str(tokenizer))
    gate=read(HERE/'../slot_calls/audit.json')['decision']
    need(gate['eligible'] is False and not all(gate['checks'].values()),'wrong branch')
    out.mkdir()
    for task in CONTRACT:
        p=out/task
        p.mkdir()
        data=read(root/(task+'-inputs.json'))
        need(pin(data)==read(HERE/(task+'-index.json'))['inputs'],'input')
        fit,dev=data['fit'],data['dev']
        answers,stats=nearest(fit,dev,task)
        save(p,task,'nearest',dev,answers,stats,tok)
        if task=='tags':
            for arm,answers,stats in tagger(fit,dev):save(p,task,arm,dev,answers,stats,tok)


if __name__=='__main__':
    need(len(sys.argv)==4,'outside_jobs.py INPUT_DIR TOKENIZER NEW_OUTPUT')
    main(*map(Path,sys.argv[1:]))
