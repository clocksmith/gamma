"""Train-state corrections on fixed public adapters. No assessment input before locking."""
import json,os,time,sys
from pathlib import Path
import torch as t
import numpy as np
import query_train as orig
import query_window as local
import qr,guard_grid
from batches import message,GROUPS
from turn_guard import corrections,CORRECTIONS,METHODS,MERGED,need

OUT=Path('observed')

def store(p,d):
    with p.open('x') as f: print(json.dumps(d,sort_keys=True,allow_nan=False),file=f)

def discrepancy(a,b):
    v=t.as_tensor(a,dtype=t.float64)
    w=t.as_tensor(b,dtype=t.float64)
    need(v.shape==w.shape and t.isfinite(v).all() and t.isfinite(w).all(),'score comparison')
    return dict(error=float((v-w).abs().max()),changes=int(((v>0)!=(w>0)).sum()))

def capture(api,m,groups,group,part,emit):
    tick=time.monotonic()
    windows=[];x=[];rows=[];raw=[];times=0.
    m.observe_queries=True
    try:
        for records,p in groups:
            now=time.monotonic()
            scores=p.margins(m,[]).detach()
            times+=time.monotonic()-now
            block=local.build(p,m)
            windows.append(block)
            x.append(block.q[local.recent(p)].flatten(0,1))
            raw.extend(scores.tolist())
            rows.extend(r['id'] for r in records)
            m.context=None
    finally:
        m.context=None
        m.observe_queries=False
        m.active=[]
    y=local.full_scores(api,m,windows,None)
    stacked=t.cat(x).numpy()
    need(len(stacked)==7*len(rows) and len(set(rows))==len(rows),'tap alignment')
    emit('capture',group=group,split=part,seconds=time.monotonic()-tick,forward_s=times,
         inputs=qr.sha(stacked.tobytes()),count=len(rows),live_bytes=sum(a.storage() for a in windows),
         score=discrepancy(raw,y))
    return dict(blocks=groups,windows=windows,x=stacked,ids=rows,base=raw)

def new_set(tok,Paths):
    rows=orig.data('guard/additional.json')
    need(len(rows)==32,'transfer list')
    return [(block,Paths([tok.encode(message('Answer the factual question.',r['text'])).ids for r in block]))
            for block in (rows[:16],rows[16:])]

def source(old,g,mode):
    root=old/'runs'/g
    raw=(root/(mode+'.bin')).read_bytes()
    entry=orig.data(root/'locked.json')
    need(qr.sha(raw)==entry[mode],'adapter source')
    return raw

def prepare(live,g,train,protect,old,emit):
    before=time.monotonic()
    a,b=orig.decode('lora',source(old,g,'lora'),live)[1]
    sols,num=corrections(a.numpy(),train['x'],protect['x'])
    timing=time.monotonic()
    hashes={}
    for name,value in sols.items():
        param=t.from_numpy(value.astype('<f4')),b
        blob=orig.encode('lora',param,live)
        need(len(blob)==86016,'factor size')
        file=OUT/g/(name+'.bin')
        with file.open('xb') as f:f.write(blob)
        need(file.read_bytes()==blob,'factor serialization')
        hashes[name]=qr.sha(blob)
    hashes.update({n:qr.sha(source(old,g,n)) for n in ('integer','lora')})
    store(OUT/g/'design.json',dict(hashes=hashes,proof=num))
    emit('correction',group=g,seconds=time.monotonic()-before,fit_s=timing-before,
         design=qr.sha((OUT/g/'design.json').read_bytes()),kept=num['kept'])
    return hashes

def get(live,old,g,name,hashes):
    if name=='qbase':return None,None
    k=name.removesuffix('_q16')
    blob=source(old,g,k) if k in ('integer','lora') else (OUT/g/(k+'.bin')).read_bytes()
    need(qr.sha(blob)==hashes[k],'program changed')
    if name=='integer' or name!=k:return blob,None
    return None,orig.decode('lora',blob,live)

def evaluate(api,live,panels,g,old,hashes,emit):
    m=live.m
    fresh={}
    with (OUT/g/'margins.jsonl').open('x') as scores:
        for name in METHODS:
            tick=time.monotonic()
            payload,setting=get(live,old,g,name,hashes)
            action=live.move if name=='integer' else lambda blob,undo=False:guard_grid.apply(live,blob,undo)
            install=action(payload) if payload else None
            profiles={}
            try:
                for split,s in panels.items():
                    start=time.monotonic()
                    values=local.full_scores(api,m,s['windows'],setting).tolist()
                    read=time.monotonic()
                    other=None
                    if name=='qbase':
                        other=s['base']
                    elif split=='more':
                        # Recompute the same further questions through all 48 applications.
                        other=orig.read(m,s['blocks'],setting)
                    profile=dict(suffix_s=read-start,replay_s=time.monotonic()-read)
                    if other is not None:
                        profile['check']=discrepancy(values,other)
                    profiles[split]=profile
                    for key,v in zip(s['ids'],values,strict=True):
                        print(json.dumps(dict(group=g,arm=name,split=split,id=key,margin=v),
                                         allow_nan=False),file=scores)
                scores.flush()
            finally:
                undo=action(payload,True) if payload else None
            need(live.hashes()==(live.base,live.compute) and live.current is None,'dirty query')
            emit('eval',group=g,arm=name,seconds=time.monotonic()-tick,profiles=profiles,apply=install,undo=undo)
            fresh[name]=profiles
    return fresh

def run():
    from run import model,initialize,tokenizer,root,Paths,emit
    old=Path(os.environ['QUERY'])
    tick=time.monotonic()
    need(qr.sha((root/'tokenizer.json').read_bytes())==orig.PIN,'tokenizer')
    m=initialize()
    m.__class__=local.install(model)
    need(tuple(qr.sha(qr.buf(m.layers[s][orig.WEIGHT].half())) for s in orig.SITES)==orig.FP16,'other sites')
    reference=orig.State(m)
    others=reference.roots()
    live=qr.Query(m)
    expected=orig.data('pins.json')['base']
    need((live.original,live.half,live.base,live.compute)==tuple(expected[k] for k in ('raw','half','codes','compute')),'Q16 pin')
    emit('base',seconds=time.monotonic()-tick,roots=live.hashes(),others=others,
         code_bytes=live.q.nbytes,scale_bytes=live.scale.nbytes,view_bytes=live.view.nbytes)
    groups=orig.data('panels.json')
    protect=capture(model,m,orig.retention(tokenizer,Paths),'all','keep',emit)
    train={};frozen={}
    for g in GROUPS:
        (OUT/g).mkdir()
        train[g]=capture(model,m,orig.blocks(groups[g],'fit',tokenizer,Paths),g,'fit',emit)
        frozen[g]=prepare(live,g,train[g],protect,old,emit)
    store(OUT/'locked.json',frozen)
    emit('lock',digest=qr.sha((OUT/'locked.json').read_bytes()),seconds=time.monotonic()-tick)
    # Only now build either evaluation panel.
    further=capture(model,m,new_set(tokenizer,Paths),'all','more',emit)
    for g in GROUPS:
        dev=capture(model,m,orig.blocks(groups[g],'val',tokenizer,Paths),g,'val',emit)
        evaluate(model,live,dict(fit=train.pop(g),keep=protect,val=dev,more=further),g,old,frozen[g],emit)
        del dev
    need(live.hashes()==(live.base,live.compute) and reference.roots()==others,'final startup')
    restored=orig.read(m,further['blocks'],None)
    need(restored==further['base'],'base logit replay')
    emit('complete',roots=live.hashes(),others=others,seconds=time.monotonic()-tick)

if __name__=='__main__':run()
