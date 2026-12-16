"""Check fixed segmenters on the three other partitions before spending new model calls."""
from pathlib import Path
import json
import sys

import torch as t
from threadpoolctl import threadpool_limits

from delimit import D,split,prepare,profiles,alternatives,infer,key
from recount import RAW,read

FIXED={'early':(.5,-1.,0.),'late':(.5,0.,0.),'split':(.5,-1.,0.)}


def folds(folder,hidden,raw):
    source=profiles(folder,hidden,raw)
    prior=read(RAW/'read-folds.json')
    for f in range(4):
        train,test=split(folder,f)
        assert len(train)==192 and len(test)==64
        progs={d:prepare(train,test,x) for d,x in source.items()}
        for family,data in alternatives(progs):
            by_case=[]
            header=progs[6][1]
            for row,item in zip(test,data,strict=True):
                a,pairs=infer(item,header,D[row['action']],FIXED[family])
                vals=[v for k,v in pairs]==[v for k,v in row['args']]
                success=pairs==row['args']
                ok=a==row['action']
                by_case.append([key(row['case']),D[row['action']],int(ok),int(vals),int(success),int(ok and success),key([a,pairs])])
            assert {x[0]for x in by_case}=={x[0]for x in prior[2*f]['marks']}
            cost=sum(p[2] for k,p in progs.items() if family=='split' or k==(6 if family=='early' else 48))
            yield dict(fold=f,family=family,rule=FIXED[family],marks=by_case,dense=cost)


if __name__=='__main__':
    t.set_num_threads(1)
    with threadpool_limits(limits=1):
        print(json.dumps(list(folds(*map(Path,sys.argv[1:]))),sort_keys=True,separators=(',',':')))
