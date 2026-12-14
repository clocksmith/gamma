"""No model, development labels, or public training texts needed for these tests."""
from itertools import product
from pathlib import Path
import json,math,tempfile
import numpy as np
import outside_jobs as ext
import judge_jobs as judge
import audit_jobs as audit
from copy import deepcopy


def errors(f):
    try:f()
    except ValueError:return
    raise AssertionError('accepted corrupt data')


def tests():
    total=0
    words=[''.join(x) for i in range(5) for x in product('AB',repeat=i)]
    for a,b in product(words,repeat=2):
        assert ext.distance(a,b)==judge.lev(a,b)==judge.lev(b,a)
        total+=1
    for raw,ok,pair in [('A B C',True,(True,True,0,3)),(' A B\nC ',True,(True,False,0,3)),
                        ('A B C',False,(False,False,3,0)),('A B C D',True,(False,False,1,3)),
                        ('B C',True,(False,False,1,0)),('A c C',True,(False,False,1,2))]:
        q=judge.metric(raw,'A B C',ok)
        assert (q['exact'],q['literal'],q['distance'],q['aligned'])==pair
    # Check the optimized path against exhaustive scoring including both boundaries.
    seed=np.random.default_rng(915)
    paths=0
    for n,k in product(range(1,6),range(2,6)):
        for _ in range(4):
            scores=seed.normal(size=(n,k))
            matrix=seed.normal(size=(k+1,k+1))
            def value(p):
                y=(k,*p,k)
                return math.fsum(scores[j,z]+matrix[y[j],z] for j,z in enumerate(p))+matrix[y[-2],k]
            assert tuple(ext.best(scores,matrix))==max(product(range(k),repeat=n),key=value)
            paths+=1
    with tempfile.TemporaryDirectory() as d:
        base=Path(d)
        (base/'tags').mkdir()
        check=base/'tags'/'base.private'
        cases=[{'case':str(i)} for i in range(48)]
        def check_one(m):
            r={c['case']:[13,judge.END] for c in cases}
            r['1']=m
            z=dict(arm='base',task='tags',n=48,tokens=sum(map(len,r.values())),sha=judge.pin(r),
                   batches=[dict(keys=list(r),output_ids=judge.pin(r))])
            check.write_bytes(judge.pack(r))
            check.with_suffix('.json').write_bytes(judge.pack(z))
            judge.outputs(base,'tags','base',dict(visible=dict(dev=cases)))
        check_one([judge.END])
        check_one([42]*48)
        for m in ([judge.END,5,judge.END],[42]*47,[-2,judge.END],[False,judge.END],[200058,judge.END]):
            errors(lambda:check_one(m))
        check.write_text('{"key":1,"key":1}')
        errors(lambda:judge.read(check))
    cases={'i':dict(target=judge.digest(b'A B C'))}
    record={'i':dict(**judge.metric(' A B C','A B C',True),tokens=4,ids=judge.pin([5,6,7,judge.END]))}
    assert audit.tabulate(record,cases)['exact']==1 and audit.tabulate(record,cases)['literal']==0
    for k,v in [('distance',2),('aligned',2),('reference','x'*64),('exact',False),('literal',True),
                ('terminated',False),('tokens',0)]:
        c=deepcopy(record)
        c['i'][k]=v
        errors(lambda:audit.tabulate(c,cases))
    assert not audit.gate(20,24,48,[])['eligible']
    assert audit.gate(19,24,48,[])['eligible']
    assert not audit.gate(18,23,48,[])['eligible']
    assert not audit.gate(0,48,48,[2])['eligible']
    assert audit.gate(51,64,128,[])['eligible'] and not audit.gate(52,64,128,[])['eligible']
    for task in judge.TASKS:audit.membership(task)
    assert audit.history.check()==audit.read(audit.HERE/'history.json')
    print('verified',total,'edit distances and',paths,'Viterbi paths, termination, syntax and corrupt output checks')


if __name__=='__main__':tests()
