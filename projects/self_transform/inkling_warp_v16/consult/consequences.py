"""Resolve each job and request. Count exactly which source contributed useful information."""
from collections import Counter
from pathlib import Path
import sys

from assign import ROOT, order, packed, TASKS
from score import read
from paired import read_arm
from report import replay


def compare_jobs(folder,decision,truth,code,report):
    actual=read(truth)
    r=replay(folder,decision,truth,code)
    assert packed(r)==report.read_bytes()
    methods=['plain','retrieve','cache']
    arms={k:read_arm(folder,k)[0]['base'] for k in methods}
    arms['code']=read(code)['rule']
    jobs={}
    totals=Counter()
    pattern=Counter()
    improve=Counter()
    for j in TASKS:
        group=[k for t,z,k in order() if z==j and t>=16]
        correct={m:sum(v[k]==actual[k] for k in group) for m,v in arms.items()}
        picked=r['paths']['both20'][j]
        assert picked[0]==picked[1]
        result=correct[picked[0]]
        regret=max(correct[m] for m in methods)-result
        jobs[j]=dict(selected=picked[0],correct=result,gap=regret,scores=correct)
        totals['ideal']+=result+regret
        totals['selected']+=result
        totals['same_best']+=int(regret==0)
        for k in group:
            bits=''.join('1' if arms[m][k]==actual[k] else '0' for m in arms)
            pattern[bits]+=1
            for idx,m in enumerate(methods):
                if bits[idx]=='1' and bits[:3].count('1')==1:
                    improve[m]+=1
    assert sum(pattern.values())==160 and totals['ideal']==r['oracle']['one_path_per_job']
    assert totals['selected']==r['proposals']['both20']['quality']['joint']
    assert r['with_code']['one_per_request']==160-pattern['0000']
    detail=dict(job_summary=totals,by_job=jobs,only_model_right=improve,
                pattern_order=list(arms),correctness=pattern)
    return detail


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    report=compare_jobs(*map(Path,sys.argv[1:6]))
    print(report['job_summary'],report['only_model_right'],report['correctness'])
    with Path(sys.argv[6]).open('xb') as f:f.write(packed(report))
