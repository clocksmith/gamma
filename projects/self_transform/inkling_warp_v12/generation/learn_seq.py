"""The common fitting budget, uncompressed and small LoRAs, and three paired operators."""
from __future__ import annotations
import hashlib,os,sys,gc,time,json
from pathlib import Path
import torch as t
import backprop as bp
import peft_session as ps
import group_fit as fit
import group_ops as gqa
import compact
import factor12
import target_loss as cost
from read_cases import need,pin

# Do not use interim task outcomes to change this list.
ARMS=('rank4','q2','fwht','shift','real','sibling','cross')
MODES={'shift':(0,0),'real':(0,4),'sibling':(0,3),'cross':(1,3)}
DROP={'no-spin':2,'no-wave':1,'no-both':0}
NOW=time.perf_counter


def event(kind,**kw):
    print(json.dumps(dict(event=kind,when=time.strftime('%FT%TZ',time.gmtime()),rss=ps.peak(),**kw),
                     allow_nan=False),flush=True)


def stamp(m):
    return pin({k:hashlib.sha256(memoryview(x.reshape(-1).view(t.uint8).numpy()).cast('B')).hexdigest()
                  for k,x in sorted(m.d.items())})


def write(out,label,packet):
    file=out/(label+'.bin')
    with file.open('xb') as f:f.write(packet)
    need(file.read_bytes()==packet,'saving')
    return dict(sha=hashlib.sha256(packet).hexdigest(),bytes=len(packet))


def unpack(label,packet):
    if label=='rank4':return [factor12.unpack(packet)]
    if label in ('q2','fwht'):return [compact.unpack(packet)]
    raise ValueError('unsupported adapter')


def stable(m,rt):
    need(not rt.active and rt.root==rt.sha,'unexpected state')
    for k,x in m.attention.layers.items():
        need(x.data_ptr()==rt.matrices[k].ctypes.data and
             m.d[f'model.layers.{k}.'+bp.O] is x and x.grad is None and not x.requires_grad,'unbound weights')


def setup(m,api,path):
    arrays=bp.bind(m,api,path).matrices
    rt=gqa.Runtime(arrays,path)
    stable(m,rt)
    return rt


def shared(m,rt,rows,folder):
    from run import model
    model.guard(32)
    stable(m,rt)
    begin=NOW()
    initial=[cost.trace(q) for q in cost.order(rows,0,2)]
    h=bp.features(m,initial[0][0])
    head=cost.compare(m,h,initial[0][1])
    del h
    event('head',**head)
    start,grads,log=bp.gradient_start(m,initial,cost.objective(m))
    log.update(head=head,seconds=NOW()-begin,sha=pin(rows))
    ps.record(folder/'initial.json',log)
    event('start',s=log['seconds'],n=log['inputs'],loss=log['initial'])
    return start,grads


def learn(m,rt,rows,arm,start,grads,out):
    from run import model
    model.guard(32)
    stable(m,rt)
    begin=NOW()
    paired=arm in MODES
    if paired:
        learner=fit.Learner(start,*MODES[arm])
        learner.start(m,grads)
    elif arm=='rank4':learner=bp.LowRank(start,4,False)
    elif arm in ('q2','fwht'):learner=compact.Compact(start,arm=='fwht')
    else:raise ValueError('arm')
    training=[]
    obj=cost.objective(m)
    for epoch in (1,2,3):
        for group in cost.order(rows,epoch):
            model.guard(32)
            tick=NOW()
            step=len(training)
            tree,labels,n=cost.trace(group)
            args=(tree,lambda h:obj(h,labels),step)
            r=learner.update(m,rt,*args) if paired else learner.update(m,*args)
            stable(m,rt)
            r.update(epoch=epoch,step=step,n=n,ids=[q['case'] for q in group],
                     s=NOW()-tick,nodes=len(tree.ids),peak_kib=ps.peak())
            training.append(r)
            event('update',arm=arm,**r)
    need(len(training)==24,'training length')
    fit_s=NOW()-begin
    raw=learner.packet() if arm!='rank4' else factor12.pack(learner)
    note=write(out,arm,raw)
    strict=(out/(arm+'.bin')).read_bytes()
    audit={}
    if paired:
        audit=learner.compare(rt)
        audit['start']=learner.start_check
        install=rt.move([strict])
        try:
            score=cost.fit_results(m,rows)
        finally:
            rt.move([])
        need(audit['entry']['states']==install['states'],'different learner and file')
    else:
        hooks=unpack(arm,strict)
        if arm!='rank4':audit=learner.compare()
        for k,pair in learner.current().items():
            need(all(t.equal(x.view(t.int32),y.view(t.int32)) for x,y in zip(pair,hooks[0][k],strict=True)),'copy')
        score=cost.fit_results(m,rows,hooks)
        audit.update(live_bytes=sum(x.nbytes for a,b in hooks[0].values() for x in (a,b)))
    stable(m,rt)
    elapsed=NOW()-begin
    result=dict(steps=training,packet=note,fit=score,work=fit_s,checks=audit,total_s=elapsed)
    ps.record(out/(arm+'-fit.json'),result)
    event('fit',arm=arm,hits=score['hits'],n=score['n'],loss=score['loss'],s=elapsed,packet=note)


def fit_all(m,rt,rows,folder,arms=ARMS):
    need(len(rows)==8 and len(set(r['case'] for r in rows))==8,'supports')
    start,g,=shared(m,rt,rows,folder)
    for arm in arms:
        try:learn(m,rt,rows,arm,start,g,folder)
        except OverflowError as problem:
            need(arm in MODES and not rt.active and rt.root==rt.sha,'overflow handling')
            ps.record(folder/(arm+'-failed.json'),dict(arm=arm,overflow=str(problem)))
            event('disqualified',arm=arm,reason='overflow')
        gc.collect()
    if 'sibling' in arms and (folder/'sibling-fit.json').exists():
        for tag,mode in DROP.items():write(folder,tag,gqa.ablate((folder/'sibling.bin').read_bytes(),mode))
    stable(m,rt)


def serve_packet(rt,label,packet):
    start=NOW()
    if label in MODES or label in DROP:
        hooks=()
        change=rt.move([packet])
        live=0
    else:
        hooks=unpack(label,packet)
        live=sum(v.nbytes for a,b in hooks[0].values() for v in (a,b))
        change=None
    return hooks,dict(start_s=NOW()-start,packed=len(packet),live=live,install=change)


def remove(rt):
    start=NOW()
    change=rt.move([]) if rt.active else None
    return dict(return_s=NOW()-start,undo=change)
