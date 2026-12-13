"""Training on 48 public cases per policy. No validation input to any update."""
import time, json, sys, gc
from pathlib import Path

import torch as t
import pair_map as p
import fit_step as opt
import window as last
from batches import GROUPS,SITES,WEIGHT,PIN,budget
from precision import FP16
from train import blocks
from lattice import State
from experiment import data,lines,exact,retention
from pair_map import need

LORA=('fixed_one','rank_four')
ALL=(*p.NAMES,*LORA)

def to_bytes(ab):
    return b''.join(bytes(p.raw(x.contiguous())) for x in ab)

def read_factors(blob,arm):
    k=1 if arm=='fixed_one' else 4
    need(len(blob)==4*(p.W+p.H)*k,'wrong float cost')
    x=t.frombuffer(bytearray(blob),dtype=t.float32)
    return x[:p.W*k].view(k,p.W),x[p.W*k:].view(p.H,k)

def signed(w):
    units,_=p.row_factor(w.live.m.head)
    return units,units*w.live.scale[23][:,0]

def counterpart(writer,blob):
    units,stored=p.row_factor(writer.live.m.head)
    name,ab=p.parse(blob,writer.base,stored)
    need(name=='translation','only translation has this equivalent')
    return ab.flatten()[None,:].float(),units[:,None]*writer.live.scale[23]

def scores(api,m,full,ab):
    return t.cat([d.scores(api,m,ab) for d in full])

def movement(ab,budget):
    if ab is None:return budget
    a,b=ab
    # ||B A||_F^2 = tr(B^T B A A^T).
    a=a.double()
    b=b.double()
    return float(((b.T@b)*(a@a.T)).sum().clamp_min(0).sqrt())

def fit(api,writer,cache,arm,dest,emit):
    full,mini,y=cache
    start=time.monotonic()
    live=writer.live
    m=live.m
    units,u=signed(writer)
    budget=float(u.double().norm())*p.W**.5
    need(writer.current is None and live.roots()==writer.base,'starting state')
    integer=arm in p.NAMES
    need(arm in ALL,'unexpected condition')
    codes=packet=ab=None
    for step in range(25):
        before=time.monotonic()
        z,g=mini.scores(api,m,ab,vjp=True)
        vjp=time.monotonic()-before
        stat=opt.losses(z,y)
        if integer:
            if packet is not None:
                removed=writer.move(packet,True)
                need(removed['crossed']==applied['crossed'],'threshold inverse')
            table=opt.contract(mini.key,g,u,live.q[23],units,arm)
            codes,advance=opt.sweep(z,y,table,codes,step)
            del table
            packet=writer.packet(arm,codes)
            applied=writer.move(packet)
            advance.update(commit=applied)
        else:
            if ab is None:
                ab=opt.seed_factors(g,u,p.W,1 if arm=='fixed_one' else 4)
            ab,advance=opt.continuous(z,y,mini.key,g,ab)
        distance=movement(ab,budget)
        if arm=='fixed_one':need(distance<=budget*(1+1e-6),'norm cap')
        emit('step',arm=arm,step=step,derivative_s=vjp,seconds=time.monotonic()-before,
             movement=distance,scores=z.tolist(),**stat,**advance)
    payload=packet if integer else to_bytes(ab)
    path=dest/(arm+'.bin')
    with path.open('xb') as fp:fp.write(payload)
    need(path.read_bytes()==payload,'failed save')
    small=mini.scores(api,m,ab)
    observed=scores(api,m,full,ab)
    error=last.compare(observed,small)
    if integer:
        restored=writer.move(payload,True)
        need(restored['crossed']==applied['crossed'],'end inverse')
    need(writer.current is None and live.roots()==writer.base,'fit restoration')
    sha=p.digest(payload)
    emit('endpoint',arm=arm,sha=sha,bytes=len(payload),scores=observed.tolist(),
         discrepancy=error,seconds=time.monotonic()-start,**opt.losses(observed,y))
    return sha

def decide(m,blocks,ab=None):
    arms=[] if ab is None else [{23:ab}]
    return [value for rows,q in blocks for value in q.margins(m,arms).tolist()]

def flatten(blks):
    return [r for records,_ in blks for r in records]

def save(stream,group,arm,split,rows,values):
    for row,x in zip(rows,values,strict=True):
        print(json.dumps(dict(group=group,id=row['id'],arm=arm,split=split,margin=x),
                         allow_nan=False),file=stream)
    stream.flush()

def evaluate(group,writer,dev,unrelated,dest,manifest,out,emit,order):
    m=writer.live.m
    def one(arm):
        start=time.monotonic()
        ab=None
        install=inverse=None
        if arm not in ('q16','replay'):
            name='translation' if arm=='equivalent' else arm
            blob=(dest/(name+'.bin')).read_bytes()
            need(p.digest(blob)==manifest[name],'file changed')
            if arm=='equivalent':
                ab=counterpart(writer,blob)
            elif name in LORA:
                ab=read_factors(blob,name)
            else:
                install=writer.move(blob)
        before=time.monotonic()
        val=decide(m,dev,ab)
        split=time.monotonic()
        keep=decide(m,unrelated,ab)
        finish=time.monotonic()
        m.active=[]
        if install:
            inverse=writer.move(blob,True)
            need(install['crossed']==inverse['crossed'],'mismatched threshold count')
        need(writer.current is None,'return to base')
        emit('evaluation',arm=arm,install=install,inverse=inverse,load_s=before-start,
             dev_s=split-before,unrelated_s=finish-split,seconds=time.monotonic()-start)
        save(out,group,arm,'val',flatten(dev),val)
        save(out,group,arm,'keep',flatten(unrelated),keep)
        return val,keep
    before=one('q16')
    exact('q16',[v for v in lines('controls.jsonl') if v['group']==group],flatten(dev),before[0])
    results={a:one(a) for a in order}
    linear=one('equivalent')
    delta=[last.compare(t.tensor(x,dtype=t.float64),t.tensor(y,dtype=t.float64))
           for x,y in zip(linear,results['translation'],strict=True)]
    after=one('replay')
    need(before==after,'fresh output mismatch')
    need(writer.base==writer.live.roots() and p.hashes(writer.live)==writer.views,'end hash')
    emit('restored',codes=writer.base,compute=writer.views,translation_difference=delta)

def run(g):
    need(g in GROUPS,'unknown development group')
    start=time.monotonic()
    from run import model,tokenizer,root,initialize,Paths,emit
    need(p.digest((root/'tokenizer.json').read_bytes())==PIN,'changed tokenizer')
    records=data('panels.json')
    need(data('layout.json')==budget(records,tokenizer),'wrong batches')
    dest=Path('runs')/g
    dest.mkdir()
    m=initialize()
    m.__class__=last.install(model)
    need(tuple(p.digest(p.raw(m.layers[s][WEIGHT].half())) for s in SITES)==FP16,'wrong half words')
    writer=p.Writer(State(m))
    train=blocks(records[g],'fit',tokenizer,Paths)
    j=GROUPS.index(g)
    order=ALL[j:]+ALL[:j]
    u,raw_head=p.row_factor(m.head)
    norm=float(m.layers[23][WEIGHT].double().norm())
    size=float((u*writer.live.scale[23][:,0]).double().norm())*p.W**.5
    emit('start',group=g,codes=writer.base,compute=writer.views,readout=p.digest(raw_head),
         amplitude=p.digest(p.raw(u)),amplitude_bytes=u.nbytes,head_bytes=len(raw_head),order=order,
         movement=size,expected=int(u.count_nonzero())*p.W,norm=norm,seconds=time.monotonic()-start)
    cache=last.capture(model,m,train,emit)
    with (dest/'fit.jsonl').open('x') as fitlog:
        def observed(event,**fields):
            if event=='endpoint':
                save(fitlog,g,fields['arm'],'fit',flatten(train),fields['scores'])
            emit(event,**fields)
        methods={a:fit(model,writer,cache,a,dest,observed) for a in order}
    with (dest/'locked.json').open('x') as fp:print(json.dumps(methods,sort_keys=True),file=fp)
    emit('locked',sha=p.digest((dest/'locked.json').read_bytes()),seconds=time.monotonic()-start)
    del cache,train
    gc.collect()
    dev=blocks(records[g],'val',tokenizer,Paths)
    stay=retention(tokenizer,Paths)
    with (dest/'results.jsonl').open('x') as out:
        evaluate(g,writer,dev,stay,dest,methods,out,emit,order)
    emit('done',group=g,seconds=time.monotonic()-start)

if __name__=='__main__':run(sys.argv[1])
