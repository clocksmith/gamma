"""Replay the decision boundary on captured states. Score later, in a process with the answer key."""
import argparse
import json
from pathlib import Path
import resource
import sys

import numpy as np
from learn import queue, packed, now, ARMS, COUNT
from compile_row import head, capped
from rows import asset, authorize, D, digest, floats, EXTERNAL, check

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import verify
from chronology import order


def run(src,raw,record,store,ledger_pin,dest):
    data=queue(src)
    summary,rows=verify(record,src)
    serialized=(store/'ledger.json').read_bytes()
    check(digest(serialized).hex()==ledger_pin)
    register=json.loads(serialized)
    check(register['mode']==summary['mode']==data['mode'])
    check(register['source']==digest(src.read_bytes()).hex())
    all_rows=np.memmap(record/'samples.f32',mode='r',dtype='<f4').reshape(-1,2,6,D)
    check(digest(all_rows[:COUNT]).hex()==register['observations'])
    check(len(rows)==480)
    scale,no,yes=asset(raw.read_bytes())
    check(len(raw.read_bytes())==13824)
    x=head(all_rows[:len(rows),:,5],scale)
    no_f=floats(no).astype('f8')
    yes_f=floats(yes).astype('f8')
    original=np.stack((no_f,yes_f),axis=1)
    logits=capped(x@original)
    recorded=np.array([[v['scores'] for v in e['fields']] for e,_,_ in rows])
    delta=abs(recorded-logits)
    same=(logits.argmax(-1)==recorded.argmax(-1))
    check(delta.max()<.002)
    check(same.all())
    # The emitter has no evaluand labels. File selection is fixed by the requested role and question.
    names=[a[0] for a in ARMS]
    output={name:{} for name in ['base','unrounded']+names}
    logs=[]
    row=yes.copy()
    base_hash=digest(row)
    def classify(w,v):
        a=float(capped(w@v))
        b=float(capped(no_f@v))
        return [a-b,str(int(a>b))]
    for i,(turn,job,key) in enumerate(order()):
        event=rows[i][0]
        check(event['job']==job and i==event['i'])
        output['base'][key]=''.join(f['chosen'] for f in event['fields'])
        if turn<16:
            # Fit was batched at the 16-example boundary. Never claim a prequential prediction here.
            for name in names+['unrounded']:output[name][key]=output['base'][key]
            continue
        item={'i':i,'job':job,'arms':{}}
        book=register['jobs'][job]
        vec=(store/(job+'.f64')).read_bytes()
        check(digest(vec).hex()==book['real'])
        direct=yes_f+np.frombuffer(vec,'<f8').reshape(2,D)
        output['unrounded'][key]=''.join(classify(d,v)[1] for d,v in zip(direct,x[i],strict=True))
        # Deterministic varying order for host measurements only.
        for name in sorted(names,key=lambda n:digest((n+key).encode())):
            fn=store/(job+'-'+name+'.bin')
            pin=bytes.fromhex(book['files'][name]['hash'])
            a=now()
            buf=fn.read_bytes()
            b=now()
            program=authorize(buf,data['jobs'][job],data['profile'],pin,row)
            c=now()
            times=dict(fetch=b-a,verify=c-b,install=0,recover=0,decide=0)
            bits=[];gaps=[]
            for f in range(2):
                t=now()
                external=program.apply(row,f)
                u=now()
                try:
                    w=(external if external is not None else floats(row)).astype('f8')
                    gap,bit=classify(w,x[i,f])
                    gaps.append(gap)
                    bits.append(bit)
                finally:
                    v=now()
                    if program.mode!=EXTERNAL:
                        program.apply(row,f,True)
                    check(digest(row)==base_hash)
                    z=now()
                times['install']+=u-t
                times['decide']+=v-u
                times['recover']+=z-v
            item['arms'][name]={'gap':gaps,'times':times,'bytes':len(buf),'wall':now()-a}
            output[name][key]=''.join(bits)
        logs.append(item)
    # Independent cancellation and repeats, including installing one field with its sibling unused.
    checks=0
    cancelled=0
    start=now()
    for name in names:
        for job,key in sorted(data['jobs'].items()):
            attr=register['jobs'][job]['files'][name]
            buf=(store/(job+'-'+name+'.bin')).read_bytes()
            h=authorize(buf,key,data['profile'],bytes.fromhex(attr['hash']),row)
            for f in (1,0,1,0):
                try:
                    value=h.apply(row,f)
                    if h.mode!=EXTERNAL:
                        check(digest(row)==h.finish[f])
                    else:
                        check(digest(value)==h.finish[f])
                    if checks%2==0: raise InterruptedError
                except InterruptedError:
                    cancelled+=1
                finally:
                    if h.mode!=EXTERNAL:h.apply(row,f,True)
                    check(digest(row)==base_hash)
                checks+=1
    elapsed=now()-start
    dest.mkdir(exist_ok=False)
    result=packed(output)
    (dest/'predictions.json').write_bytes(result)
    (dest/'timing.jsonl').write_bytes(b''.join(packed(q) for q in logs))
    receipt=dict(ledger=ledger_pin,source=digest(src.read_bytes()).hex(),capture=register['observations'],
        head_parity=int(same.sum()),max_error=float(delta.max()),median_error=float(np.median(delta)),
        roles=len(register['jobs']),active=len(logs),repeats=checks,cancellations=cancelled,
        extra_verification_ns=elapsed,initial_row=base_hash.hex(),restored_row=digest(row).hex(),
        outcome=digest(result).hex(),rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (dest/'report.json').write_bytes(packed(receipt))
    print(receipt)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('src','raw','record','store','ledger_pin','dest'):
        p.add_argument(arg,type=str if arg=='ledger_pin' else Path)
    run(**vars(p.parse_args()))
