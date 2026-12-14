"""A CPU transformer with three ordinary o_proj arrays owned by Doppler's software device."""
from __future__ import annotations
import os,sys,gc,time,weakref,json,hashlib,ctypes
from pathlib import Path
import torch as t
from read_cases import pin,need
import group_ops as op
import learn_seq as learn
import backprop as bp
import stream12,measure
import peft_session as ps
import pipe_gqa as link
from functions_data import supports

NOW=time.perf_counter
IN=Path('functions-run')
OUT=Path('hybrid-run')
STATES=('','A','AB','B','','B','BA','A','','BC','ABC','BC','C','')
TAG={'A':'sibling','B':'cross','C':'real'}
LORAS=('rank4','q2')


def read(q):return json.loads(Path(q).read_bytes())


class DeviceSites:
    def __init__(self,m,device):
        self.m=m
        self.device=device
        self.calls=[]
        self.overlays=[]

    def read(self,x,i,name):
        if i in op.SITES and name==bp.O:
            need(name not in self.m.layers[i] and f'model.layers.{i}.{name}' not in self.m.d,'host slot')
            need(not x.requires_grad,'inference only')
            self.calls.append(i)
            y=self.device.read(i,x.contiguous().numpy(),self.overlays)
            return t.from_numpy(y)
        return x@self.m.layers[i][name].T

    def verify(self):
        need(tuple(self.calls)==bp.TRACE,'lost recurrence')
        return dict(taps=self.calls.copy())


def deploy(m,model,device,packets,prior):
    start=NOW()
    m.__class__=ps.install(model)
    m.active=[]
    slots={k:m.layers[k][bp.O].detach().numpy() for k in op.SITES}
    need(op.anchors(slots)==prior['root'],'root')
    weak=[]
    for i in op.SITES:
        slot=m.layers[i][bp.O]
        need(slot is m.d[f'model.layers.{i}.'+bp.O] and slots[i].ctypes.data==slot.data_ptr(),'alias')
        need(slot.dtype==t.float32 and slot.is_contiguous() and not slot.requires_grad and slot._base is None,'resident')
        # Guard against any other key addressing this storage.
        ptr=slot.untyped_storage().data_ptr()
        need(sum(v.untyped_storage().data_ptr()==ptr for v in m.d.values())==1,'alias in dictionary')
        weak.append((weakref.ref(slot),weakref.ref(slots[i]),weakref.ref(slots[i].base)))
    del slot
    roots=link.register(slots,packets,STATES)
    for tag,name in TAG.items():
        need(roots['flat'][tag]==read(IN/(name+'.json'))['action']['install']['states'],'training registration')
    device.provision(slots,packets,roots)
    # Wipe and retire all bootstrap views before installing the first teacher or program.
    # These anonymous allocations in this disposable process do not map model files.
    for i in op.SITES:
        slots[i].fill(0)
        del m.d[f'model.layers.{i}.'+bp.O]
        del m.layers[i][bp.O]
    slots.clear()
    gc.collect()
    expired=[all(r() is None for r in triple) for triple in weak]
    need(expired==[True]*3,'stale staging view')
    trim=int(ctypes.CDLL(None).malloc_trim(0)) if sys.platform.startswith('linux') else None
    m.attention=DeviceSites(m,device)
    attached={}
    for name in LORAS:
        raw=packet(name)
        v,=learn.unpack(name,raw)
        attached[name]=device.attach(name,{i:tuple(x.detach().contiguous().numpy() for x in ab) for i,ab in v.items()})
        attached[name]['payload']=len(raw)
        del v
    return dict(digests=roots,expired=expired,trim=trim,attached=attached,seconds=NOW()-start,
                upload_bytes=3*4*3072*2304,backup_weight_bytes=0)


def packet(label):
    target=read(IN/(label+'-fit.json'))['packet']
    raw=(IN/(label+'.bin')).read_bytes()
    need(len(raw)==target['bytes'] and hashlib.sha256(raw).hexdigest()==target['sha'],'fitted packet')
    return raw


def nontarget(m):
    excluded={f'model.layers.{i}.'+bp.O for i in op.SITES}
    rest={k:v for k,v in m.d.items() if k not in excluded}
    need(len(rest)==819,'non-target tensors')
    return pin({k:hashlib.sha256(memoryview(x.reshape(-1).view(t.uint8).numpy()).cast('B')).hexdigest()
                for k,x in sorted(rest.items())})


def score(serve,device,base,probes,adapters):
    start=NOW()
    j=len(device.calls)
    logits=serve.facts(probes,adapters)
    order=sorted(base,key=lambda k:(len(base[k]),k))
    z=serve.full([base[k] for k in order],adapters)
    need(len(device.calls)==j+14,'projection count')
    return dict(facts=logits,keys=order,next_ids=z.argmax(1).tolist(),complete=hashlib.sha256(
                memoryview(z.contiguous().numpy()).cast('B')).hexdigest(),seconds=NOW()-start,
                calls=[list(c) for c in device.calls[j:]])


def run():
    from run import initialize,model,tokenizer
    need(sys.argv[1:]==['--hybrid'] and t.get_num_threads()==6,'environment')
    t.set_grad_enabled(False)
    check=read('shape.json')
    need(check['products']==108 and check['overflow'] and max(check['max_relative'].values())<.0001,'shape')
    prior=read(IN/'opening.json')
    close=read(IN/'closing.json')
    need(close['whole']==prior['full'] and close['root']==prior['root'],'CPU return')
    rows,requests,meta=supports(tokenizer)
    need(meta==read('functions.json'),'workload')
    packets={k:packet(name) for k,name in TAG.items()}
    del rows
    probes=measure.keep(tokenizer)
    start=NOW()
    m=initialize()
    full=learn.stamp(m)
    outside=nontarget(m)
    need(full==prior['full'],'model revision')
    learn.event('ready',whole=full,seconds=NOW()-start)
    with link.Client() as device:
        meta=deploy(m,model,device,packets,prior)
        ps.record(OUT/'provision.json',dict(whole=full,other=outside,setup=meta,device=device.bound))
        learn.event('released',seconds=meta['seconds'],expired=meta['expired'])
        serve=stream12.Run(m,model,None)
        history={}
        base=requests['base']
        for j,name in enumerate(STATES):
            move=device.move(name) if j else None
            report=score(serve,device,base,probes,())
            pair=[report['complete'],report['facts']['raw_sha']]
            repeated=history.setdefault(name,pair)==pair
            ps.record(OUT/f'step-{j:02d}.json',dict(state=name,move=move,repeat=repeated,**report))
            learn.event('move',state=name,j=j,repeat=repeated,seconds=report['seconds'])
            need(repeated,'peel changed a logit')
        for label,tag in (('base',''),('rank4',''),('q2',''),('sibling','A'),('cross','B')):
            adapters=[label] if label in LORAS else []
            move=device.move(tag) if tag else None
            j=len(device.calls)
            x=score(serve,device,base,probes,adapters)
            ids,work=serve.generate(base,adapters)
            need(x['complete']==work['first_logits'],'hybrid prefill mismatch')
            if not adapters:need(history[tag]==[x['complete'],x['facts']['raw_sha']],'repeat after cache')
            ps.record(OUT/(label+'.private'),ids)
            delta=device.calls[j:]
            need(len(delta)==7*(3+len(work['elapsed'])),'cache calls')
            timing=dict(count=len(delta),rows=sum(tick[1] for tick in delta),
                   device_ms=sum(tick[2] for tick in delta),wall_s=sum(tick[3] for tick in delta))
            serve.release()
            undo=device.move('') if tag else None
            ps.record(OUT/(label+'.json'),dict(label=label,move=move,undo=undo,work=work,dispatch=timing,**x))
            learn.event('generated',arm=label,s=work['seconds'],n=work['emitted'])
        end=score(serve,device,base,probes,())
        need(history['']==[end['complete'],end['facts']['raw_sha']],'base logits')
        complete=device.finish()
    rest=nontarget(m)
    need(rest==outside and complete['end']['closing']==prior['root'],'closing')
    ps.record(OUT/'closing.json',dict(end=end,transfers=complete,other=rest,rss=ps.peak(),elapsed=NOW()-start))
    learn.event('finished',s=NOW()-start,end=rest)


if __name__=='__main__':run()
