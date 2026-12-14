"""Causal CPU generation. Outputs go to a local, private numerical file, never to an interpreter."""
import os,gc,time,sys,json,hashlib
from pathlib import Path
from collections import Counter
import torch as t
import peft_session as ps
import measure,reader12,full_lora
from read_cases import pin,need
from incremental import Cache,wire
from lang_inputs import panel,STOP,LIMIT

NOW=time.perf_counter
OUT=Path('languages-run')
WORK=Counter()


def event(event,**kw):
    print(json.dumps(dict(event=event,time=time.strftime('%FT%TZ',time.gmtime()),
        peak=ps.peak(),**kw),allow_nan=False),flush=True)


def anchors(m):
    start=NOW()
    values={}
    for key,x in sorted(m.d.items()):
        need(x.is_contiguous(),'anchor')
        values[key]=hashlib.sha256(memoryview(x.reshape(-1).view(t.uint8).numpy()).cast('B')).hexdigest()
    return dict(whole=pin(values),count=len(values),attention=m.attention.anchor(),s=NOW()-start)


def begin(m):
    from run import model
    model.guard(32)
    m.active=[]
    m.attention.count.clear()
    if m.product is not None:m.product.open()


def end(m,n):
    z=m.attention.verify()
    need(z['calls']==288 and z['active']==(288 if m.product else 0),'teacher uses')
    if m.product is not None:z.update(m.product.finish(n))
    WORK.update(z)
    WORK.update(dict(nodes=n,forwards=1))


def forward(m,ids,tail=True):
    begin(m)
    m.dist=t.empty((len(ids),0))
    m.conv=m.history.conv
    hid=m.hidden(ids)
    m.history.verify()
    z=m.logits(hid[-1:] if tail else hid).contiguous()
    need(z.shape[1]==200058 and bool(t.isfinite(z).all()),'logits')
    end(m,len(ids))
    return z


def qualify(m,regular,increment,seqs,arm):
    from run import Paths
    start=NOW()
    m.__class__=regular
    direct=[]
    for n in range(3,-1,-1):
        tree=Paths([v[:len(v)-n] for v in seqs])
        begin(m)
        m.conv=tree.conv
        m.dist=tree.dist
        z=m.logits(m.hidden(tree.ids)[tree.ends])
        end(m,len(tree.ids))
        direct.append(z)
    m.__class__=increment
    m.history=Cache(len(seqs),max(map(len,seqs)))
    for j,v in enumerate(seqs):
        m.history.prefill(j,len(v)-4)
        forward(m,v[:-4])
    checks=[]
    for k,ref in enumerate(direct):
        m.history.step(list(range(len(seqs))))
        z=forward(m,[v[k-4] for v in seqs],False)
        checks.append(dict(step=k,full=ref.argmax(1).tolist(),fast=z.argmax(1).tolist(),
                           error=(ref-z).abs().amax(1).tolist()))
    del m.history
    result=dict(checks=checks,elapsed=NOW()-start,arm=arm)
    ps.record(OUT/(arm+'-cache.json'),result)
    event('cache',arm=arm,error=max(max(v['error']) for v in checks),
          changes=sum(a!=b for v in checks for a,b in zip(v['full'],v['fast'])))
    need(all(tup['full']==tup['fast'] and max(tup['error'])<=.25 for tup in checks),'cache discrepancy')


def generate(m,increment,rows,arm,group,limit):
    roster=sorted(rows,key=lambda k:(len(rows[k]),k))
    m.__class__=increment
    for no in range(0,len(roster),8):
        batch=roster[no:no+8]
        start=NOW()
        WORK.clear()
        m.history=Cache(len(batch),max(len(rows[k])+limit for k in batch))
        answer=[[] for _ in batch]
        for j,k in enumerate(batch):
            m.history.prefill(j,len(rows[k]))
            logits=forward(m,rows[k])
            answer[j].append(int(logits[0].argmax()))
            event('prefill',arm=arm,group=group,case=k,n=len(rows[k]),s=NOW()-start)
        mid=NOW()
        size=m.history.bytes()
        ticks=1
        while True:
            live=[j for j,v in enumerate(answer) if v[-1]!=STOP and len(v)<limit]
            if not live:break
            m.history.step(live)
            z=forward(m,[answer[j][-1] for j in live],False)
            for j,token in zip(live,z.argmax(1).tolist(),strict=True):answer[j].append(token)
            ticks+=1
            if ticks%32==0:event('advance',arm=arm,group=group,part=no,tick=ticks,lanes=len(live),s=NOW()-mid)
        done=NOW()
        del m.history
        n=sum(len(rows[k]) for k in batch)
        emitted=sum(map(len,answer))
        need(WORK['nodes']==n+emitted-len(batch),'accounting')
        path=f'{arm}-{group}-{no}'
        ps.record(OUT/(path+'.private'),dict(zip(batch,answer,strict=True)))
        heads={k:dict(prefix=len(rows[k]),pin=pin(rows[k]),count=len(v),ended=v[-1]==STOP,sha=pin(v))
               for k,v in zip(batch,answer,strict=True)}
        data=dict(arm=arm,group=group,limit=limit,part=no,prefill_s=mid-start,decode_s=done-mid,
                  n=n,emitted=emitted,cache=size,work=dict(WORK),items=heads)
        ps.record(OUT/(path+'.json'),data)
        event('generated',**{k:v for k,v in data.items() if k!='items'},ends=sum(v['ended'] for v in heads.values()))


def keep(m,regular,batch,arm):
    m.__class__=regular
    begin(m)
    info,rows=measure.forward(m,batch)
    end(m,info['nodes'])
    ps.record(OUT/(arm+'-retain.json'),dict(info=info,rows=rows))
    event('keep',arm=arm,**info)
    return info['sha']


def main():
    from run import initialize,model,tokenizer
    need(sys.argv[1:]==['--open-development'] and t.get_num_threads()==6,'environment')
    start=NOW()
    docs,meta=panel(tokenizer)
    need(json.loads(Path('cases_lang.json').read_bytes())==meta,'prompts')
    probes=measure.keep(tokenizer)
    ordinary=full_lora.install(model,ps.install(model))
    incremental=full_lora.install(model,wire(model))
    m=initialize()
    ref=measure.forward(m,probes)[0]['sha']
    m.attention=measure.Products(m,full_lora.SHAPES)
    m.attention.gain=1.
    m.product=None
    frozen=anchors(m)
    event('startup',**frozen)
    registry=reader12.pins()
    for q in [None,*registry]:
        arm=q['label'] if q else 'base'
        if q:
            model.guard(40)
            a,b,c,report=reader12.load(os.environ['LANG_FILES'],q)
            m.product=full_lora.Overlay(os.environ['ROUTED'],a,b,c)
            m.attention.overlay=a
            del a,b,c
            ps.record(OUT/(arm+'-loaded.json'),report)
            checks=full_lora.inspect(m.product)
            ps.record(OUT/(arm+'-numeric.json'),checks)
            event('loaded',arm=arm,numerical=checks['maximum'],**report)
        score=keep(m,ordinary,probes,arm)
        need(q or ref==score,'unadapted graph')
        qualify(m,ordinary,incremental,[r[2] for r in probes[:4]],arm)
        for name in ([arm] if q else list(docs)):
            generate(m,incremental,docs[name],arm,name,LIMIT[name])
        m.attention.overlay={}
        m.product=None
        gc.collect()
        end_state=anchors(m)
        need(frozen['whole']==end_state['whole'] and frozen['attention']==end_state['attention'],'weight change')
        need(keep(m,ordinary,probes,'after-'+arm)==ref,'replay')
        ps.record(OUT/(arm+'-detached.json'),dict(before=frozen,after=end_state,replay=ref))
    final=dict(original=ref,anchor=frozen,peak=ps.peak(),seconds=NOW()-start,threads=t.get_num_threads())
    ps.record(OUT/'exit.json',final)
    event('exit',**final)


if __name__=='__main__':main()
