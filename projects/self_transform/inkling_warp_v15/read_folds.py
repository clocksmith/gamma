"""Cross-fit the two fixed readouts on fitting requests only. No development labels."""
import sys
from pathlib import Path
import json
import torch as t
from desks import inputs,key
from field_data import states
from read_grade import records
from ranges import packed,fit,decode,infer


def check(source,capture,study):
    # Recover exactly the original order before splitting, two requests per operation.
    tasks=list(inputs(source))
    rows=[(d,r) for d,f,v,q in tasks for r in f+v]
    fold={r['case']:j//2 for d,f,v,q in tasks for a in {r['action'] for r in f+v}
          for j,r in enumerate([r for r in f+v if r['action']==a])}
    assert len(fold)==256
    h=states(source,capture)
    early=records(h,capture,study,6)
    for i in range(4):
        train=[w for w in rows if fold[w[1]['case']]!=i]
        test=[w for w in rows if fold[w[1]['case']]==i]
        assert len(train)==192 and len(test)==64
        for depth,b in ((6,early),(48,h)):
            x,mu=packed(train,b)
            packet,info=fit(train,x,mu,.5)
            mu,p,a,f,v=decode(packet,info)
            z,_=packed(test,b,mu)
            got=infer(z,test,p,a,f,v)
            marks=[[key(r['case']),d,r['action'],int(y==[r['action'],r['args']]),key(y)]
                   for (d,r),y in zip(test,got,strict=True)]
            yield dict(fold=i,depth=depth,**info,marks=marks)


if __name__=='__main__':
    t.set_num_threads(1)
    print(json.dumps(list(check(*map(Path,sys.argv[1:]))),sort_keys=True,separators=(',',':')))
