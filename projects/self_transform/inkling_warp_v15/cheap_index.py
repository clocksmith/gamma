"""Cost-free-to-Inkling control. Use public training-source requests from CLINC150 only."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
import unicodedata

NAMES="""account_blocked apr are_you_a_bot bill_balance cancel credit_limit credit_limit_change
distance fun_fact goodbye insurance_change no oil_change_when pin_change plug_type report_lost_card
rollover_401k routing text time travel_alert travel_notification w2 what_are_your_hobbies what_can_i_ask_you
where_are_you_from whisper_mode who_made_you""".split()
SHA='e54fe8f5d6454a158cf26135d588ebee73cc4c28b37ba78131d6e65ab1d16e92'


def check(ok,title):
    if not ok:
        raise ValueError(title)


def samples(path):
    data=Path(path).read_bytes()
    check(sha256(data).hexdigest()==SHA,'source')
    entries=defaultdict(dict)
    total=0
    for i,(x,y) in enumerate(json.loads(data)):
        if y in NAMES:
            key=' '.join(unicodedata.normalize('NFKC',x).casefold().split())
            entries[key].setdefault(y,(x,i))
            total+=1
    check(total==2800,'selection')
    byname=defaultdict(list)
    for k,d in entries.items():
        if len(d)==1:
            y,(x,i)=next(iter(d.items()))
            h=sha256(('st15lex1|'+k).encode()).hexdigest()
            byname[y].append((h,i,x))
    batches=[sorted(byname[y]) for y in NAMES]
    check(min(map(len,batches))>=80,'too few')
    return batches


def benchmark(path):
    import numpy as np
    import scipy,sklearn
    from sklearn.feature_extraction.text import TfidfVectorizer
    cases=samples(path)
    def rows(seq):
        data=[r for items in cases for r in items[seq]]
        return [x for _,_,x in data],sha256(json.dumps([i for _,i,_ in data]).encode()).hexdigest()
    test,key=rows(slice(-16,None))
    gold=np.arange(28).repeat(16)
    out=dict(source=SHA,test=key,support=list(map(len,cases)),names=NAMES,
             versions=[np.__version__,scipy.__version__,sklearn.__version__],scores=[])
    for k in (4,8,64):
        train,fit=rows(slice(k))
        labels=np.eye(28).repeat(k,axis=0)
        g,sim=0.,0.
        sizes=[]
        for kind,span in [('word',(1,2)),('char_wb',(3,5))]:
            vec=TfidfVectorizer(analyzer=kind,ngram_range=span,token_pattern=r'(?u)\b\w+\b' if kind=='word' else None)
            a=vec.fit_transform(train)
            b=vec.transform(test)
            sizes.append([a.shape[1],a.nnz])
            g=g+(a@a.T).toarray()/2
            sim=sim+(b@a.T).toarray()/2
        def score(method,pred):
            idx=gold*28+pred
            counts=np.bincount(idx,minlength=28*28)
            return [method,[[int(i),int(counts[i])] for i in np.flatnonzero(counts)]]
        results=[score('nearest',sim.argmax(1)//k),score('mean',(sim@labels).argmax(1))]
        for reg in (.1,1.):
            beta=np.linalg.solve(g+reg*np.eye(len(g)),labels)
            results.append(score('ridge '+str(reg),(sim@beta).argmax(1)))
        out['scores'].append(dict(per_intent=k,fit=fit,sizes=sizes,results=results))
    print(json.dumps(out,separators=(',',':'),sort_keys=True))


if __name__=='__main__':
    benchmark(sys.argv[1])
