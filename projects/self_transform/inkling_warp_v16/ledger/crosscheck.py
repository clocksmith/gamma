"""Recompute paired outcomes from the printed decisions using only the standard library."""
from pathlib import Path
from collections import defaultdict
import hashlib
import itertools
import json
import sys


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(data,truth,base):
    ledger=json.loads(data.read_bytes())
    assert sha(truth)==ledger['truth']=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    for file,digest in ledger['inputs'].items():
        p=(base/file).resolve()
        assert p.is_relative_to(base.resolve()) and sha(p)==digest
    ids=ledger['order']
    labels=json.loads(truth.read_bytes())
    assert set(ids)==set(labels) and len(ids)==160
    votes=ledger['methods']
    jobs=[i.split('-')[0]for i in ids]
    assert len(set(jobs))==20 and all(jobs.count(j)==8 for j in jobs)
    pairs=list(itertools.combinations(sorted(votes),2))
    assert set(ledger['contrasts'])=={a+' -> '+b for a,b in pairs}
    correct=[labels[k]for k in ids]
    for name,method in votes.items():
        ans=method['answers']
        assert len(ans)==160 and all(x in ('00','10','01','11') for x in ans)
        assert method['later']==dict(first=sum(x[0]==y[0] for x,y in zip(ans,correct)),
            second=sum(x[1]==y[1] for x,y in zip(ans,correct)),joint=sum(x==y for x,y in zip(ans,correct)))
        if 'before' in method:
            assert 0<=method['before']<=320
            assert method['all_correct']==method['before']+method['later']['joint']
        if 'worker_ms' in method['cost']:
            p=method['cost']
            assert p['worker_ms']>=p['later_ms']>0
    for a,b in pairs:
        row=ledger['contrasts'][a+' -> '+b]
        first=votes[a]['answers']
        second=votes[b]['answers']
        d=defaultdict(int)
        up=down=any_right=0
        for i,j in enumerate(jobs):
            x=first[i]==correct[i]
            y=second[i]==correct[i]
            d[j]+=y-x
            up+=y and not x
            down+=x and not y
            any_right+=x or y
        assert d==row['job_net'] and up==row['gained'] and down==row['lost']
        assert any_right==row['either']==160-row['both_wrong']
        assert row['up']==sum(v>0 for v in d.values()) and row['tied']==sum(v==0 for v in d.values())
        assert row['up']+row['tied']+row['down']==20
        rest=[sum(v for k,v in d.items()if k!=j)for j in d]
        assert (min(rest),max(rest))==(row['without_one_min'],row['without_one_max'])
        # Independent subset-sum check with integer polynomial coefficients.
        poly=[1]
        for n in map(abs,d.values()):
            left=poly+[0]*n
            right=[0]*n+poly
            poly=[v+w for v,w in zip(left,right)]
        assert sum(poly)==row['signs_total']==1048576
        assert sum(v for k,v in enumerate(poly) if abs(2*k+1-len(poly))>=abs(up-down))==row['signs_as_extreme']
    print(len(votes),'methods',len(pairs),'pairs',len(ids),'later requests verified')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    verify(*map(Path,sys.argv[1:]))
