"""Unrestricted lexical control with literal two-instruction generation."""
import json,sys,time
from pathlib import Path
from collections import Counter
import numpy as np
from two_desks import CODES,ALPHABET,EOS,NL,load,digest,need,pin,norm


def targets(source,info,part):
    texts=[]
    labels=[]
    for row in info['panel'][part]:
        for j in (0,1):
            text,label=source[row['source'][j]]
            need(label==info['labels'][row['labels'][j]] and digest(text)==row['words'][j],'source')
            texts.append(text)
            labels.append(info['labels'].index(label))
    return texts,labels


def check(data,info):
    need(len(info['labels'])==len(set(info['labels']))==32,'32 desks')
    seen=set()
    pairs=set()
    for tag,n in (('fit',8),('dev',4)):
        texts,labels=targets(data,info,tag)
        keys=set(map(norm,texts))
        cross=set(zip(labels[0::2],labels[1::2]))
        need(keys.isdisjoint(seen) and len(keys)==n*64,'reuse')
        need(len(cross)==n*32 and cross.isdisjoint(pairs) and
             (cross=={(y,x) for x,y in cross}),'pair reuse or imbalance')
        seen.update(keys)
        pairs.update(cross)
        need(all(Counter(labels[j::2])==Counter({k:n for k in range(32)}) for j in (0,1)),'exposure')
    return info['sealed']['count']==192


def render(pred):
    return [CODES[pred[0]],NL,CODES[pred[1]],EOS]


def main(rows,info):
    need(check(rows,info),'split')
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    import scipy.sparse as sparse
    import sklearn
    train,y=targets(rows,info,'fit')
    dev,_=targets(rows,info,'dev')
    begin=time.perf_counter()
    views=[TfidfVectorizer(analyzer='word',ngram_range=(1,2),stop_words='english'),
           TfidfVectorizer(analyzer='char_wb',ngram_range=(3,5))]
    def features(texts,fit):
        return normalize(sparse.hstack([(v.fit_transform if fit else v.transform)(texts) for v in views],format='csr'))
    x=features(train,True)
    x=x.toarray()
    avg=x.mean(0)
    x-=avg
    z=np.eye(32)[y]-1/32
    c=np.linalg.solve(x@x.T+.1*np.eye(len(train)),z)
    w=x.T@c
    offset=avg@w
    compile_s=time.perf_counter()-begin
    vocab=json.dumps([v.get_feature_names_out().tolist() for v in views],separators=(',',':'),ensure_ascii=False).encode()
    payload=dict(utf8_vocabulary=len(vocab),idf=sum(v.idf_.nbytes for v in views),offset=offset.nbytes,coefficients=w.nbytes)
    start=time.perf_counter()
    prediction=np.asarray(features(dev,False)@w-offset).argmax(1).reshape(-1,2).tolist()
    outputs=[render(v) for v in prediction]
    seconds=time.perf_counter()-start
    accurate=[render(row['labels'])==p for row,p in zip(info['panel']['dev'],outputs,strict=True)]
    stats=dict(n=len(accurate),jobs=sum(accurate),lost=accurate.count(False),
               components=sum(sum(x==y for x,y in zip(pr,row['labels'])) for pr,row in zip(prediction,info['panel']['dev'])),
               rejected=sum(accurate)>=64)
    return dict(sklearn=sklearn.__version__,format='two codes plus exit',manifest=pin(info),payload=payload,
          outputs=outputs,stats=stats,input_bytes=x.nbytes,compile_s=compile_s,serve_s=seconds)


if __name__=='__main__':
    print(json.dumps(main(load(sys.argv[1]),json.loads(Path(sys.argv[2]).read_bytes())),indent=1,sort_keys=True))
