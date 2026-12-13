"""Exercise the archived training and acceptance interfaces end to end.
Artificial data and a tiny graph with full-shaped weights. No checkpoint or panel inputs.
"""
import json,sys,os,tempfile
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack,chdir
from types import SimpleNamespace
import torch as t
import experiment as ex, direct as d, check_integer as check
import train as tr, lattice as l, fixture, check_control as cc
from batches import SITES,WEIGHT,ARMS

def record(path,value):
    Path(path).write_text(json.dumps(value,allow_nan=False))
def output(path,rows):
    Path(path).write_text(''.join(json.dumps(v,allow_nan=False)+'\n' for v in rows))

def make_model():
    layers={}
    roots=[]
    fp=[]
    for s in SITES:
        q,v=fixture.truth(s)
        w=q*v
        layers[s]={WEIGHT:w}
        fp.append(l.sha(w.half()))
        roots.append(l.sha(q,v))
    return SimpleNamespace(layers=layers),roots,fp
def main():
    t.set_num_threads(1)
    t.manual_seed(524)
    m,roots,fp=make_model()
    g='solo-S2'
    keep=[dict(id=f'keep-{i:02d}',text='test',gold='YES' if i%2 else 'NO') for i in range(16)]
    def rows(name,n):return [dict(id=name+str(i),pair=i//2,gold='YES' if i%2 else 'NO') for i in range(n)]
    train=rows('testfit',48)
    val=rows('testval',32)
    def make(block):
        n=len(block)
        key=t.randn(n,l.W)*.01
        def margins(m,active):
            if m._resume is None:
                h=key.tanh()
                if m._save_prefix:m._capture=(key,(key,),(key,[key]),h)
            else:h=m._resume[-1]
            for s in (17,17,17,23):
                z=h@m.layers[s][WEIGHT].T
                if active:
                    a,b=active[0][s]
                    z=z+(h@a.T)@b.T
                if m._taps is not None:
                    m._taps.append((s,h.detach(),z))
                    z.retain_grad()
                h=h+.2*t.nn.functional.pad(z.tanh(),(0,l.W-l.H))
            return (h[:,0]-h[:,1])*12
        return (block,SimpleNamespace(margins=margins,ids=range(n),total=n*5))
    fit=[make(train)]
    dev=[make(val)]
    retain=[make(keep)]
    with ExitStack() as ctx,t.no_grad():
        ctx.enter_context(chdir(ctx.enter_context(tempfile.TemporaryDirectory())))
        for module in (cc,check,l):ctx.enter_context(patch.object(module,'Q16',roots if module is check else tuple(roots)))
        ctx.enter_context(patch.object(cc,'FP16',tuple(fp)))
        ctx.enter_context(patch.object(l,'DOMAIN',b'Inkling v11 Q16 row code add\x00'+b''.join(map(bytes.fromhex,roots))))
        ctx.enter_context(patch.object(ex,'blocks',lambda *args:dev))
        ctx.enter_context(patch.object(ex,'retention',lambda *args:retain))
        st=l.State(m)
        views=tuple(l.sha(m.layers[s][WEIGHT]) for s in SITES)
        for r,v in zip(train,d.evaluate(m,fit),strict=True):r['base']=v
        record('panels.json',{g:dict(fit=train,val=val)})
        record('retain.json',keep)
        record('layout.json',{g:{'fit':{'blocks':[dict(nodes=48,n=48,tokens=240)]}}})
        output('controls.jsonl',[dict(id=r['id'],arm='q16',group=g,margin=v)
                                 for r,v in zip(val,d.evaluate(m,dev),strict=True)])
        ref=Path('reference/runs')
        target=ref/g
        target.mkdir(parents=True)
        events=[]
        def emit(e,**kw):events.append(dict(event=e,rss_kib=123,**kw))
        emit('loaded',threads=6)
        for name,bo in [('fp16',fp),('q16',roots)]:
            for s,b in zip(SITES,bo,strict=True):emit(name,site=s,sha=b)
        emit('begin',group=g,sha=list(views),seconds=1.)
        pref,svd=tr.prepare(m,fit,emit)
        locked={}
        with (target/'fits.jsonl').open('x') as stream:
            for arm,params in zip(ARMS,[svd,tr.plain(5140)],strict=True):
                locked[arm]=tr.fit_arm(m,fit,pref,g,arm,params,target,stream,emit)
        record(target/'locked.json',locked)
        emit('sealed',sha=cc.sha(target/'locked.json'),seconds=1.)
        tr.validate(m,g,dev,locked,target,emit)
        emit('done',group=g,sha=list(views),seconds=2.)
        output(ref/(g+'.trace.jsonl'),events)
        cc.check(g,ref)
        print('Synthetic LoRA pipeline checked.',flush=True)
        for size in (512,1024):
            events=[]
            path=Path('runs')/f'{g}-{size}'
            path.mkdir(parents=True)
            emit('loaded',threads=6)
            emit('ready',codes=roots,view_sha=views,scales_bytes=18432,codes_bytes=28311552,view_bytes=56623104)
            result=d.fit(st,fit,g,size,path,emit)
            emit('locked',group=g,size=size,seconds=1.,sha=l.sha(result[0]))
            ex.test(g,size,st,views,result,None,None,path,emit)
            emit('done',group=g,size=size,roots=roots,seconds=2.)
            output(Path('runs')/(path.name+'.trace.jsonl'),events)
            check.record_check(g,size)
            print('Synthetic training, commit, replay, undo and accounting checked.',size,flush=True)
if __name__=='__main__':main()
