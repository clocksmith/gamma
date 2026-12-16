"""Intervene on saved attention corrections while keeping the entire schedule."""
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
import json
import math
import resource
import sys

import torch as t

from mask import HERE, attach, check, emit, rows, runtime, Resident, sha, source
from common import NAMES
from sidecar import coefficients
from mediation import TRACE

# Full factorial at trained strength, one identical repeat and six
# equal-squared-norm comparisons. Outer layers always keep the edit.
VISITS='v111 v100 v010 v001 v110 v011 v000 v101 rep010 e100 e010 e001 e110 e011 e101'.split()
FAMILIES=('qonly','konly','vonly','core','outer','middlekv')


def included(arm,i,f):
    if arm in FAMILIES[:3]:
        return int(FAMILIES[f]==arm)
    center=6<=i<18
    if arm=='middlekv':
        return int(center and f>0)
    check(arm in ('core','outer'),'unknown subset')
    return int(center==(arm=='core'))


def scale(arm,slot,f):
    if arm in FAMILIES:
        return included(arm,TRACE[slot],f)
    check(arm in VISITS,'bad treatment')
    if not 6<=slot<42:
        return 1.
    bits=arm[-3:]
    on=int(bits[(slot-6)//12])
    return on*math.sqrt(3/bits.count('1')) if arm.startswith('e') else float(on)


@contextmanager
def activate(session,arm,blob):
    """Each call, including prefill, must visit exactly 48 ordered Q/K/V triples."""
    a=session.model.attention
    check('read' not in vars(a) and 'verify' not in vars(a),'occupied')
    read,verify=a.read,a.verify
    vec,gain=coefficients(blob,False)
    keys=NAMES[:3]
    schedule=[[scale(arm,s,f)*gain[4*i+f] for f in range(3)] for s,i in enumerate(TRACE)]
    check(all(x and math.isfinite(x) for x in gain),'source')
    counters=dict(calls=0,rows=0,taps=0,corrected=0)
    def see(x,i,name):
        y=read(x,i,name)
        if name in keys:
            slot,f=divmod(counters['taps'],3)
            check(slot<len(TRACE) and i==TRACE[slot] and keys[f]==name,'visit order')
            counters['taps']+=1
            if slot==f==0:
                counters['rows']+=len(x)
            coeff=schedule[slot][f]
            if coeff:
                col,row=vec[f]
                y.addr_(t.mv(x,col),row,alpha=coeff)
                counters['corrected']+=1
        return y
    def finish():
        out=verify()
        check(counters['taps']==144,'incomplete attention')
        counters['taps']=0
        counters['calls']+=1
        return out
    try:
        a.read,a.verify=see,finish
        yield counters
        check(counters['calls'] and not counters['taps'],'unfinished step')
        check(counters['corrected']==counters['calls']*sum(bool(v) for x in schedule for v in x),'dispatch')
    finally:
        del a.read,a.verify


def main(out,phase):
    check(phase in ('visits','family'),'study')
    runtime('st15_'+phase,'dev-prompts.json,retain.json')
    tok=attach()
    inputs=rows(tok,'dev')
    arms=VISITS if phase=='visits' else ['v111',*[a for a in FAMILIES if a!='outer']]
    with (HERE/'receipts/mediate01.jsonl').open() as f:
        prior=[x for x in map(json.loads,f) if x.get('arm')=='natural']
    expected={x['event']:x['sha'] for x in prior if x['event'] in ('decode','active')}
    blob=source()
    emit(event='plan',arms=arms,reference=expected,packet=sha(blob))
    s=Resident(tok)
    started=perf_counter()
    for arm in arms:
        begin=perf_counter()
        with activate(s,arm,blob) as counts:
            facts=s.facts()
            emit(event='active',arm=arm,**facts)
            if arm=='v111':
                check(facts['sha']==expected['active'],'natural logits')
            s.decode(inputs,arm,out)
        h=sha((out/(arm+'.predictions')).read_bytes())
        if arm=='v111':
            check(h==expected['decode'],'natural output')
        if arm=='v010':
            witness=(h,facts['sha'])
        if arm=='rep010':
            check((h,facts['sha'])==witness,'repeat')
        s.verify(arm,full=True)
        emit(event='count',arm=arm,elapsed=perf_counter()-begin,**counts)
        check(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20,'memory')
        check(perf_counter()-started<(75 if phase=='visits' else 36)*60,'time')
    emit(event='complete',count=len(arms),seconds=perf_counter()-started,
         peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
