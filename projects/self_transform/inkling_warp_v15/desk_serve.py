"""All six contracts, prompt-only controls, no real tool invocations."""
from pathlib import Path
import sys
import json
from time import perf_counter as tick

from mask import check, runtime, attach, Resident, sha, emit
from live import groups, write
from desks import DESKS, METHODS, key
from smallfit import ceiling

INPUTS='115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54'
STOP=200010


def load(file):
    b=file.read_bytes()
    check(sha(b)==INPUTS,'source')
    tasks=json.loads(b)
    check(set(tasks)==set(DESKS),'desks')
    for d,u in tasks.items():
        size=len(DESKS[d].split())
        check(len(u['fit'])==6*size and all(r['goal'][-1]==STOP for r in u['fit']),'fit')
        for m in METHODS:
            test=u['dev'][m]
            check(len(test)==4*size and all(set(q)=={'case','ids'} for q in test),'inputs')
            check(len(u['val'][m])==2*size,'val')
            check(len(set(q['case'] for q in test+u['fit']+u['val'][m]))==12*size,'overlap')
            for b in groups(test):
                check(max(map(len,b.values()))<=512,'prompt cap')
    return tasks


def predict(run,items,arm,out):
    start=tick()
    pred={}
    costs=[]
    for j,b in enumerate(groups(items)):
        data,info=run.serve.generate(b,limit=48)
        check(sorted(b)==sorted(data),'coverage')
        for k,v in data.items():
            stop=v[-1]==STOP
            check(0<len(v)<=48 and (len(v)==48 or stop) and STOP not in v[:-1],'stop')
            pred[k]=v
        log={k:info[k] for k in ('first_logits','output_ids','nodes','prefix','emitted','prefill_s',
                                 'decode_s','cache_bytes','inputs')}
        emit(event='batch',arm=arm,index=j,items=len(b),peak_kib=ceiling(),**log)
        costs.append(log)
    check(len(pred)==len(items),'incomplete')
    f=out/(arm+'.private')
    write(f,pred)
    emit(event='decode',arm=arm,inputs=key(items),count=len(items),output=sha(f.read_bytes()),
         seconds=tick()-start,peak_cache=max(v['cache_bytes'] for v in costs),peak_kib=ceiling())


def main(source,out):
    tasks=load(source)
    begin=tick()
    runtime('st15_desks','fit,validation,dev-prompts,retain')
    run=Resident(attach())
    emit(event='study',inputs=INPUTS,desks=list(DESKS),arms=METHODS)
    n=0
    for j,d in enumerate(DESKS):
        for k in range(3):
            m=METHODS[(j+k)%3]
            arm=d+'_'+m
            predict(run,tasks[d]['dev'][m],arm,out)
            run.verify(arm,full=k==2)
            n+=1
            check(tick()-begin<115*60,'deadline')
    emit(event='complete',count=n,seconds=tick()-begin,peak_kib=ceiling())


if __name__=='__main__':
    main(*[Path(p).resolve() for p in sys.argv[1:]])
