"""One additional direct CPU replay. Each caller sees only frozen prompt inputs."""
import sys,os
from pathlib import Path
from collections import defaultdict
from time import perf_counter_ns as tick
import torch as t
from read_sites import boot,original,verify_target
from reader import mount
from service16 import (same,Session,audit_inputs,prepare,ps,measure,read,pack,pin,
                       sweeps,require,sha,event)
from install import load_both,exercise

HERE=Path(__file__).resolve().parent
OUT=Path('integer-session')


def at_idle(serve,arm,owner,keep,base):
    p=serve.read
    require(not p.active and owner.state=='','idle')
    on=owner.switch('~')
    p.activate(True)
    z=serve.full([r[2] for r in keep])
    stats=p.stats()
    p.activate()
    off=owner.switch('')
    d=(z-base).double()
    return dict(arm=arm,on=on,off=off,projection=stats,observed=ps.summary(z,None),
                maximum=float(d.abs().max()),rms=float(d.square().mean().sqrt()))


def run():
    from run import root,tokenizer,model
    require(t.get_num_threads()==6 and sys.argv[1:]==['--serve'] and not t.cuda.is_available(),'CPU only')
    t.set_grad_enabled(False)
    start=tick()
    OUT.mkdir()
    oracle=read(HERE/'expected.json')
    require(not oracle['fixture'] and oracle['eligible'],'roster')
    prompts,layout,elapsed,f,programs,charge=prepare(tokenizer)
    require(oracle['packets']=={k:rec['sha'] for k,rec in charge['files'].items()},'packet hashes')
    keep=measure.keep(tokenizer)
    work=[j for j in layout['jobs'] if j['prompt']=='base']
    require(len(work)==75 and layout['n']==232,'workload')
    serve,scope=boot(root,model)
    p=mount(serve)
    for lib in (p.grid,p.lib):require((lib.readers(),lib.wide16())==(6,512),'product')
    event('live',site_bytes=scope['projection_bytes'],full=scope['full'])
    ref=serve.full([v[2] for v in keep])
    stats=p.stats()
    base=serve.facts(keep)
    require(base['raw_sha']==ps.summary(ref,None)['sha'],'base')
    parity=serve.parity(keep)
    p.stats()
    audit_inputs(serve,scope)
    ps.record(OUT/'opening.json',dict(scope=scope,charge=charge,order=pin(work),base=base,parity=parity,
        baseline_product=stats,setup_s=elapsed,elapsed_ns=tick()-start,reference=pin(oracle),
        code={k:sha(Path(os.environ[k]).read_bytes()) for k in ('PRODUCT_LIB','GRID_LIB','DOT_GRID')}))
    states,ledger=load_both(p.words,f,oracle)
    p.owners=states
    del oracle
    ps.record(OUT/'registration.json',ledger)
    event('registered',proof=pin(ledger))
    s=Session(serve,programs,states)
    motions={}
    for regime in ('integer','raw'):
        arms=('index','embedded') if regime=='integer' else ('embedded','index')
        motions[regime]={}
        for k in arms:
            motions[regime][k]=exercise(states[k],regime)
            audit_inputs(serve,scope)
            event('motion',regime=regime,mode=k,n=len(motions[regime][k]['changes']))
    ps.record(OUT/'changes.json',motions)
    ps.record(OUT/'idle.json',{k:at_idle(serve,k,o,keep,ref) for k,o in states.items()})
    audit_inputs(serve,scope)
    ps.record(OUT/'facts.json',sweeps(s,keep,ref))
    audit_inputs(serve,scope)
    records=defaultdict(dict)
    chronology=[]
    for i,job in enumerate(work):
        tag=job['task']
        arm=job['arm']
        batch=layout['schedule'][tag]['base'][job['group']]
        cost,out=s.request(job,batch['keys'],prompts[tag]['base'])
        meta=cost['work']
        require(all(meta[k]==batch[k] for k in ('prefix','nodes','keys')) and meta['inputs']==batch['stored'],'request')
        name=tag+'-'+arm
        require(not records[name].keys()&out.keys(),'duplicate response')
        records[name].update(out)
        chronology.append(cost)
        event('request',step=i,key=name,ns=cost['elapsed_ns'],sha=pin(out))
    ps.record(OUT/'work.json',chronology)
    info={}
    for name,items in records.items():
        with (OUT/(name+'.private')).open('xb') as dst:dst.write(pack(items))
        info[name]=dict(sha=pin(items),count=len(items),tokens=sum(map(len,items.values())))
    require(sum(z['count'] for z in info.values())==1160 and len(info)==20,'request count')
    for o in states.values():o.close()
    require(charge['digest']==sha(f),'packet stability')
    audit_inputs(serve,scope)
    final=serve.facts(keep)
    same(final,base)
    stamp=original(serve.m,p.words)
    require(all(scope[k]==v for k,v in stamp.items()),'final hash')
    ps.record(OUT/'outputs.json',info)
    end=dict(stamp=stamp,base=final,ns=tick()-start,inputs=pin(work),outputs=pin(info),peak_kib=ps.peak())
    ps.record(OUT/'closing.json',end)
    event('end',full=stamp['full'],elapsed=end['ns'])


if __name__=='__main__':run()
