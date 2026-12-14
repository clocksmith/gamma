"""Full-shaped generated graph. Exercise every file interface in a temporary directory."""
from pathlib import Path
from types import SimpleNamespace
from contextlib import ExitStack,chdir
from unittest.mock import patch
import tempfile,json,time,hashlib
import torch as t
import q17_graph as g
import q17_integer as integer
import q17_score as judge
import q17_train as run
import train,lattice as l,precision
from batches import SITES,GROUPS,WEIGHT,ARMS
from direct import evaluate

def dump(path,x):
    Path(path).write_text(json.dumps(x,allow_nan=False))
def rows(path,items):
    Path(path).write_text(''.join(json.dumps(r,allow_nan=False)+'\n' for r in items))

def model():
    m=SimpleNamespace(layers={},d={})
    for s in SITES:
        m.layers[s]={WEIGHT:t.randn(2304,3072).half().float()*.0078125}
        m.d[f'model.layers.{s}.'+WEIGHT]=m.layers[s][WEIGHT]
    m.d['model.layers.17.'+g.QNAME]=m.layers[17][g.QNAME]=(t.randn(3072,2304)*.01).bfloat16().float()
    return m
def block(records):
    n=len(records)
    x=t.randn(n,2304)*.1
    def margins(m,active):
        h=x if m._resume is None else m._resume[0]
        if m._save_prefix:m._capture=(h,(h,),(h,[h]),h)
        for s in (17,17,17,23):
            if s==23:h=t.cat([h,h[:,:768]],1)
            y=h@m.layers[s][g.SLOT[s]].T
            if active and s in active[0]:
                a,b=active[0][s]
                y=y+(h@a.T)@b.T
            if m._taps is not None:
                y.retain_grad()
                m._taps.append((s,h.detach(),y))
            h=h+.4*y[:,:2304].tanh() if s==17 else y
            if s==17 and len(h[0])==2304:h=h+.05*y[:,768:].tanh()
        return 30*((h[:,0]/6).tanh()-(h[:,1]/6).tanh())
    return (records,SimpleNamespace(ids=list(range(n)),total=n*2,margins=margins))
def exercise():
    t.manual_seed(6222)
    t.set_num_threads(2)
    with ExitStack() as stack,t.no_grad():
        stack.enter_context(chdir(stack.enter_context(tempfile.TemporaryDirectory())))
        m=model()
        group=GROUPS[0]
        def make(name,n):return [dict(id=name+str(i),pair=i//2,gold='YES' if i%2 else 'NO') for i in range(n)]
        fit,dev,keep=make('fit',48),make('val',32),make('keep',16)
        batches=[block(fit[:24]),block(fit[24:])]
        val=[block(dev)]
        ret=[block(keep)]
        o17,o23=[l.sha(*precision.quantize(m.layers[s][WEIGHT].half().float())) for s in SITES]
        q=m.layers[17][g.QNAME]
        q17=l.sha(*precision.quantize(q.half().float()))
        for mod in (l,integer,run):
            stack.enter_context(patch.object(mod,'Q16',(o17,o23)))
        for mod,key,value in [(integer,'QUERY_FLOAT',l.sha(q)),(integer,'QUERY_HALF',l.sha(q.half())),(g,'QUERY_FLOAT',l.sha(q)),
                              (integer,'QUERY_CODES',q17),(integer,'INITIAL',(q17,o23)),(judge,'Q17',q17),(judge,'O23',o23),(judge,'O17',o17)]:
            stack.enter_context(patch.object(mod,key,value))
        stack.enter_context(patch.object(integer,'DOMAIN',b'Q801 L17 queries L23 outputs with fixed Q16 L17 output\0'+bytes.fromhex(q17+o23+o17)))
        del q
        output=l.State(m)
        base=evaluate(m,batches)
        for r,z in zip(fit,base,strict=True):r['base']=z
        dump('manifest.json',[dict(group=k,split=part,id=r['id'],pair=r['pair'],gold=r['gold'])
                              for k in GROUPS for part,rs in [('fit',fit),('val',dev)] for r in rs])
        dump('panels.json',{group:dict(fit=fit,val=dev)})
        dump('layout.json',{group:{'fit':{'blocks':[dict(n=24,tokens=48,nodes=24)]*2}}})
        dump('retain.json',keep)
        raw=evaluate(m,val)
        rows('controls.jsonl',[dict(group=group,arm=a,id=r['id'],margin=z) for a in judge.judge.controls(group)
                               for r,z in zip(dev,raw,strict=True)])
        control=Path('reference')/group
        control.mkdir(parents=True)
        rows(control/'results.jsonl',[dict(group=group,arm=a,id=r['id'],margin=z) for a in ARMS for r,z in zip(dev,raw,strict=True)])
        rows(control/'fits.jsonl',[dict(group=group,arm=a,id=r['id'],margin=z,step=j) for a in ARMS for j in (0,25)
                                   for r,z in zip(fit,base,strict=True)])
        rows(control.parent/(group+'.trace.jsonl'),[dict(event='basis',scores=base)])
        out=Path('runs')/group
        out.mkdir(parents=True)
        trace=[]
        def emit(event,**kw):trace.append(dict(event=event,rss_kib=1,**kw))
        start=time.monotonic()
        emit('loaded',threads=6)
        trigger=sum(base[j+1]>base[j] for j in range(0,48,2))
        emit('start',group=group,trigger=trigger)
        prefix,initial=g.initializer()(m,batches,emit)
        with (out/'fit.jsonl').open('x') as f:
            pin=train.fit_arm(m,batches,prefix,group,'svd_lora',initial,out,f,emit)
        emit('locked',sha=pin,seconds=time.monotonic()-start)
        params=g.read_fit((out/'svd_lora.f32').read_bytes(),pin)
        run.effects(m,group,out,output,val,ret,params,emit)
        emit('done',group=group,seconds=time.monotonic()-start)
        tr=out.parent/(group+'.trace.jsonl')
        rows(tr,trace)
        def check():return judge.summarize(group,Path('runs'),Path('reference'),Path('.'))
        verdict=check()
        assert verdict['comparisons']['base3__restored3']['max_gap']==0
        results=run.lines(out/'eval.jsonl')
        results[-1]['margin']+=.01
        rows(out/'eval.jsonl',results)
        try:check()
        except ValueError:pass
        else:raise AssertionError('missed corruption')
        print('Artificial graph, both shapes, 25 updates, 8 conditions, exact restore. Tampered replay rejected.')
if __name__=='__main__':exercise()
