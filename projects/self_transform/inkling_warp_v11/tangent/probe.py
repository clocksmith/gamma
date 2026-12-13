"""Frozen fit-only probe. Run in the staged CS01 reference directory."""
from pathlib import Path
import sys, json, os, time
import torch as t
import pair_map as p
import window as w
import finite, effects
from pair_map import need
from train_five import GROUPS, SITES, WEIGHT, PIN, FP16, State, scores, blocks

def projection_response(k,writer,packet):
    """Form only one tile of physical differences at a time, before installation."""
    live=writer.live
    step,stored=p.row_factor(live.m.head)
    name,ab=p.parse(packet,writer.base,stored)
    answer=t.empty((*k.shape[:2],p.H),dtype=t.float64)
    for lo,hi in p.starts():
        src=live.q[23][lo:hi]
        dst,_=p.section(src,step[lo:hi],ab,name,lo,False)
        displacement=(dst-src.int()).double()*live.scale[23][lo:hi].double()
        answer[...,lo:hi]=k.double()@displacement.T
    return answer

def data(path):
    return json.loads(Path(path).read_text())

def original(old,g):
    # Only fitting records before the lock are references. Do not use any scores after it.
    first=None;trained={}
    with (old/(g+'.trace.jsonl')).open() as src:
        for line in src:
            x=json.loads(line)
            if x['event']=='start':first=x
            if x['event']=='cache':base=x['base']
            if x['event']=='endpoint':trained[x['arm']]=x
            if x['event']=='locked':
                lock=(old/g/'locked.json').read_bytes()
                need(p.digest(lock)==x['sha'],'wrong source lock')
                need(json.loads(lock)=={a:y['sha'] for a,y in trained.items()},'endpoints')
                return first,base,trained,x['sha']
    raise ValueError('no fitting endpoint seal')

def test_arm(api,writer,full,mini,base,g,u,h,inverse,arm,packet,ref):
    m=writer.live.m
    need(ref['sha']==p.digest(packet),'packet')
    answer=projection_response(mini.key,writer,packet)
    v,diag=effects.diagnostics(mini.key,g,u,h,inverse,answer)
    if arm=='translation':
        need(diag['best_one']<1e-9,'bad translation response')
    apply=writer.move(packet)
    need(apply['mode']==arm,'shape')
    actual=scores(api,m,full,None)
    updated=w.compare(actual,mini.scores(api,m))
    check=w.compare(actual,t.tensor(ref['scores']))
    undo=writer.move(packet,True)
    need(apply['crossed']==undo['crossed'],'inverse')
    need(t.equal(base,scores(api,m,full,None)),'score drift')
    factors=v.float().reshape(1,-1),u.float()[:,None]
    alt=scores(api,m,full,factors)
    # Keep the true full-token score for this alternative, even when a reduced
    # forward would disagree. It never enters fitting or model selection.
    report=effects.nonlinear(base,actual,alt,diag['linear'])
    return dict(arm=arm,seal=ref['sha'],apply=apply,undo=undo,
                cached_error=updated,endpoint_error=check,hidden=diag,finite=report)

def run(group):
    from run import model,initialize,tokenizer,root,Paths,emit
    start=time.monotonic()
    need(group in GROUPS and p.digest((root/'tokenizer.json').read_bytes())==PIN,'inputs')
    old=Path(os.environ['CS'])/'runs'
    first,oldbase,trained,seal=original(old,group)
    inputs=data('fitting.json')[group]
    need(set(inputs)=={'rule','fit'} and len(inputs['fit'])==48,'inputs')
    m=initialize()
    m.__class__=w.install(model)
    need(tuple(p.digest(p.raw(m.layers[s][WEIGHT].half())) for s in SITES)==FP16,'half words')
    writer=p.Writer(State(m))
    full,mini,_=w.capture(model,m,blocks(inputs,'fit',tokenizer,Paths),emit)
    base=scores(model,m,full,None)
    need(t.equal(base,t.tensor(oldbase)),'training base differs')
    logits,g=mini.scores(model,m,vjp=True)
    w.compare(base,logits)
    steps,stored=p.row_factor(m.head)
    scale=writer.live.scale[23].flatten().double()
    peaks=(scale*2**38).long()
    expected=data('independent.json')['data']
    need(t.equal(scale*2**38,peaks.double()),'nonintegral peak')
    need(first['codes']==list(writer.base) and first['compute']==writer.views,'wrong lattice')
    need(expected['q16']==writer.base[1] and first['readout']==expected['head']==p.digest(stored) and
         first['amplitude']==expected['step']==p.digest(p.raw(steps)),'wrong shared factors')
    u=steps.double()*scale
    need(t.equal(u,u.float().double()),'rounding in fixed rank-one output')
    cert=finite.certificate(mini.key.numpy(),g.numpy(),steps.numpy(),peaks.numpy())
    h=effects.jac(mini.key,g,u)
    profile,inverse=effects.profile(h)
    emit('evidence',group=group,source=seal,certificate=cert,profile=profile,
         baseline=writer.base,compute=writer.views,elapsed=time.monotonic()-start)
    for a in p.NAMES:
        prog=(old/group/(a+'.bin')).read_bytes()
        result=test_arm(model,writer,full,mini,base,g,u,h,inverse,a,prog,trained[a])
        emit('arm',elapsed=time.monotonic()-start,**result)
    need(t.equal(base,scores(model,m,full,None)),'final scores')
    emit('finished',seconds=time.monotonic()-start,group=group,
         baseline=writer.live.roots(),compute=p.hashes(writer.live))

if __name__=='__main__':run(sys.argv[1])
