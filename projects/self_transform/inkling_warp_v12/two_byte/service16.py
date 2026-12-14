"""One native Inkling CPU owner, scheduled task changes and exact return checks.

The process never sees the private answer keys or any reserved examples.
"""
from pathlib import Path
from time import perf_counter_ns as tick
from collections import defaultdict
import sys
import torch as t

from registry import LETTERS,load_both,timeline,name,index,flat
from packets import unpack
from requests16 import read,pack,pin,collect
from product import sha,require
from read_sites import boot,original,verify_target
import peft_session as ps
import measure
from learn_seq import event

HERE=Path(__file__).resolve().parent
OUT=Path('direct-service')
CHECKPOINTS={'H':'functions-run/q2.bin','M':'slot-ranks/r4.bin',
             'P':'speech-runs/phones/r4.bin','T':'speech-runs/tags/r4.bin'}
CONDITIONS=('fused','embedded','library','index')


def runfiles():
    gate=read('speech_tasks/rank-decision.json')
    require(gate['eligible'] is False and not all(gate['checks'].values()) and gate['checks']['external'],'branch')
    hashes=read(HERE/'fit-pins.json')
    paths={k:(v,hashes[k]) for k,v in CHECKPOINTS.items()}
    for k in ('slot-ranks','speech-runs'):require(Path(k+'/closing.json').exists(),'unfinished')
    for folder in ('slot_calls','speech_tasks','live-projections'):
        require(not any(Path(folder).rglob('*-judge.json')),'unexpected answer file')
    return paths


def same(q,base):
    for field in ('raw_sha','sha','yes','no','top'):require(q[field]==base[field],'probe '+field)


class Session:
    """Moves are serialized. All exits reset the physical array before changing owner."""
    def __init__(self,serve,programs,owners):
        self.stream=serve
        self.live=serve.read
        self.states=owners
        self.programs=programs
        self.used=None
        self.original_address=self.live.address

    def setup(self,tag,arm):
        start=tick()
        require(self.used is None and not self.live.active and not self.live.busy and index(tag)>0,'occupied')
        self.used=(tag,arm)
        record=None
        if arm in self.states:
            require(all(x.state=='' and x.ready for x in self.states.values()),'previous merge')
            record=self.states[arm].switch(tag)
            self.live.activate(True)
        elif arm in ('fused','library'):
            self.live.activate(False,[self.programs[k] for k in tag],arm=='library')
        else:
            require(arm in ('base','fixed','retrieved','shots','examples'),'unknown method')
        return dict(ns=tick()-start,edit=record)

    def done(self):
        start=tick()
        _,arm=self.used
        self.live.activate()
        record=self.states[arm].switch('') if arm in self.states else None
        require(self.original_address==self.live.words.ctypes.data and not self.live.active,'wrong buffer')
        self.used=None
        return dict(ns=tick()-start,edit=record)

    def probe(self,tag,arm,keep,base):
        on=self.setup(tag,arm)
        start=tick()
        z=self.stream.full([k[2] for k in keep])
        s=tick()-start
        cost=self.live.stats()
        off=self.done()
        q=ps.summary(z,None)
        d=(z-base).double()
        rec=dict(tag=tag,arm=arm,on=on,off=off,observed=q,ns=s,projection=cost,
                 maximum=float(d.abs().max()),rms=float(d.square().mean().sqrt()))
        return rec,z

    def request(self,job,keys,inputs):
        tag,arm=job['task'],job['arm']
        group={k:inputs[k] for k in keys}
        start=tick()
        on=self.setup(tag,arm)
        t0=tick()
        out,cost=self.stream.generate(group,(),job['limit'])
        eval_ns=tick()-t0
        off=self.done()
        whole=tick()-start
        perf=self.live.stats()
        require(set(out)==set(keys) and cost['output_ids']==pin(out),'emitted')
        require(perf['nodes']==cost['nodes']+cost['emitted']-len(group),'actual nodes')
        return dict(job=job,on=on,off=off,elapsed_ns=whole,generate_ns=eval_ns,projection=perf,work=cost),out


def audit_inputs(serve,scope):
    require(not serve.read.active and not serve.read.busy and not hasattr(serve.m,'history'),'boundary')
    verify_target(serve.m,serve.read.words)
    require(flat(serve.read.words)==scope['live'],'original bits')


def sweeps(session,keep,ref):
    records=[]
    for mask in range(1,16):
        tag=name(mask)
        offset=mask%len(CONDITIONS)
        runs={}
        outputs={}
        for arm in CONDITIONS[offset:]+CONDITIONS[:offset]:
            runs[arm],outputs[arm]=session.probe(tag,arm,keep,ref)
        diff={}
        for a,b in (('fused','library'),('embedded','index'),('embedded','fused'),('index','fused')):
            err=(outputs[a]-outputs[b]).double()
            diff[a+'-'+b]=dict(maximum=float(err.abs().max()),rms=float(err.square().mean().sqrt()),
                    changed=int((outputs[a].argmax(1)!=outputs[b].argmax(1)).sum()))
        records.append(dict(mask=tag,runs=runs,difference=diff))
        event('active-probes',mask=tag,hash=pin(records[-1]))
        del runs,outputs
    return records


def prepare(tokenizer):
    paths=runfiles()
    layouts,seq,elapsed=collect(tokenizer)
    require(seq==read(HERE/'requests.json'),'workload order')
    before=tick()
    f,programs,charge=unpack(paths)
    charge['preparation_ns']=tick()-before
    return layouts,seq,elapsed,f,programs,charge


def run():
    from run import root,tokenizer,model
    require(t.get_num_threads()==6 and sys.argv[1:]==['--serve'] and not t.cuda.is_available(),'cpu only')
    t.set_grad_enabled(False)
    begin=tick()
    OUT.mkdir()
    prompts,layout,elapsed,f,programs,charge=prepare(tokenizer)
    keep=measure.keep(tokenizer)
    serve,scope=boot(root,model)
    proj=serve.read
    require(proj.lib.readers()==6 and proj.lib.wide16()==512,'native threads')
    event('live',site_bytes=scope['projection_bytes'],full=scope['full'])
    ref=serve.full([v[2] for v in keep])
    stats=proj.stats()
    base=serve.facts(keep)
    require(base['raw_sha']==ps.summary(ref,None)['sha'],'base stability')
    prior=read('slot-ranks/opening.json')['probes']
    changed=[i for i,(a,b) in enumerate(zip(base['top'],prior['top'],strict=True)) if a!=b]
    cache=serve.parity(keep)
    proj.stats()
    audit_inputs(serve,scope)
    ps.record(OUT/'opening.json',dict(scope=scope,charge=charge,order=pin(layout),base=base,
              prior_top_changes=changed,parity=cache,baseline_product=stats,setup_s=elapsed,elapsed_ns=tick()-begin))
    rstart=tick()
    states,ledger=load_both(proj.words,f)
    ledger['preparation_ns']=tick()-rstart
    ps.record(OUT/'registration.json',ledger)
    event('registered',proof=pin(ledger))
    session=Session(serve,programs,states)
    motions={}
    for key in ('embedded','index'):
        motions[key]=timeline(states[key])
        audit_inputs(serve,scope)
        event('motion',mode=key,n=len(motions[key]))
    ps.record(OUT/'changes.json',motions)
    tests=sweeps(session,keep,ref)
    ps.record(OUT/'facts.json',tests)
    audit_inputs(serve,scope)
    record=defaultdict(dict)
    chronology=[]
    for j,job in enumerate(layout['jobs']):
        arm=job['arm']
        tag=job['task']
        item=layout['schedule'][tag][job['prompt']][job['group']]
        cost,out=session.request(job,item['keys'],prompts[tag][job['prompt']])
        profile=cost['work']
        require(all(profile[v]==item[v] for v in ('prefix','nodes','keys')) and
                profile['inputs']==item['stored'],'sequence IDs')
        name=tag+'-'+arm
        require(not record[name].keys()&out.keys(),'duplicate')
        record[name].update(out)
        chronology.append(cost)
        event('request',step=j,key=name,ns=cost['elapsed_ns'],sha=pin(out))
    ps.record(OUT/'work.json',chronology)
    lengths={}
    for key,items in record.items():
        with (OUT/(key+'.private')).open('xb') as file:file.write(pack(items))
        lengths[key]=dict(sha=pin(items),count=len(items),tokens=sum(map(len,items.values())))
    require(sum(z['count'] for z in lengths.values())==layout['requests'],'missing calls')
    for holder in states.values():holder.close()
    require(charge['digest']==sha(f),'program bytes')
    audit_inputs(serve,scope)
    z=serve.facts(keep)
    same(z,base)
    stamp=original(serve.m,proj.words)
    require(all(scope[k]==v for k,v in stamp.items()),'final state')
    ps.record(OUT/'outputs.json',lengths)
    end=dict(stamp=stamp,base=z,peak_kib=ps.peak(),ns=tick()-begin,inputs=pin(layout),outputs=pin(lengths))
    ps.record(OUT/'closing.json',end)
    event('end',full=stamp['full'],elapsed=end['ns'])


if __name__=='__main__':run()
