"""Locked CPU development comparison. The compiler finishes before opening validation or adapters."""
from pathlib import Path
import time,sys,gc,json
import torch as t
import direct as D
import lattice as L
from batches import GROUPS,ARMS,PIN,SITES,WEIGHT,budget,message
from train import decode,cache,blocks,save_rows
from precision import FP16
from lattice import need

def data(p):return json.loads(Path(p).read_text())
def lines(p):return [json.loads(s) for s in Path(p).read_text().splitlines()]
def begin():
    from run import model,tokenizer,root,initialize,Paths,emit
    mark=time.monotonic()
    need(L.sha((root/'tokenizer.json').read_bytes())==PIN,'wrong tokenizer')
    m=initialize()
    m.__class__=cache.install(model)
    need(tuple(L.sha(m.layers[s][WEIGHT].half()) for s in SITES)==FP16,'wrong precision')
    st=L.State(m)
    views=tuple(L.sha(m.layers[s][WEIGHT]) for s in SITES)
    emit('ready',codes=st.roots(),view_sha=views,seconds=time.monotonic()-mark,
         scales_bytes=sum(a.nbytes for a in st.scale.values()),codes_bytes=sum(a.nbytes for a in st.q.values()),
         view_bytes=sum(m.layers[s][WEIGHT].nbytes for s in SITES))
    return st,views,tokenizer,Paths,emit

def retention(tokenizer,Paths):
    rows=data('retain.json')
    need([r['id'] for r in rows]==[f'keep-{j:02d}' for j in range(16)],'bad retention')
    packet=Paths([tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in rows])
    return [(rows,packet)]
def predict(state,dev,ret,params=None):
    start=time.monotonic()
    val=D.evaluate(state.m,dev,params=params)
    midpoint=time.monotonic()
    keep=D.evaluate(state.m,ret,params=params)
    return val,keep,dict(dev_s=midpoint-start,stay_s=time.monotonic()-midpoint)
def keep_rows(f,rows,values,group,arm):
    for r,v in zip(rows,values,strict=True):
        print(json.dumps(dict(id=r['id'],group=group,arm=arm,gold=r['gold'],margin=v),allow_nan=False),file=f)
    f.flush()
def exact(arm,raw,items,ms):
    compare={r['id']:r['margin'] for r in raw if r['arm']==arm}
    need(len(compare)==len(items)==len(ms) and [compare[r['id']] for r in items]==ms,'changed raw '+arm)
def test(group,size,state,views,wh,tokenizer,Paths,out,emit):
    primary=size==512
    walsh='walsh'+str(size)
    packet,roots,initial=wh
    stored=(out/(walsh+'.bin')).read_bytes()
    need(stored==packet,'edited WH01 bytes')
    records=data('panels.json')[group]
    control=Path('reference')/'runs'/group
    first=next(r for r in lines(control.parent/(group+'.trace.jsonl')) if r['event']=='basis')
    need(initial==first['scores'],'training precondition mismatch')
    dev=blocks(records,'val',tokenizer,Paths)
    keep=retention(tokenizer,Paths)
    labels=[r for rs,p in dev for r in rs]
    known=lines(control/'results.jsonl')
    base,retain,cost=predict(state,dev,keep)
    exact('q16',known,labels,base)
    emit('base',**cost,values=base,retention=retain,stay_nodes=len(keep[0][1].ids),stay_tokens=keep[0][1].total)
    with (out/'eval.jsonl').open('x') as f,(out/'retention.jsonl').open('x') as g:
        if primary:
            keep_rows(g,keep[0][0],retain,group,'q16')
        def installed(p,arm,expected=None):
            details=D.measure(state,p)
            add=D.time_change(state,add=p)
            if expected is not None:need(add['codes']==expected,'regeneration mismatch')
            val,stay,times=predict(state,dev,keep)
            save_rows(f,labels,val,group,arm)
            keep_rows(g,keep[0][0],stay,group,arm)
            rem=D.time_change(state,remove=p)
            D.clean(state,views)
            emit('tested',arm=arm,sha=L.sha(p),bytes=len(p),displacement=details,
                 install=add,inverse=rem,**times)
        installed(stored,walsh,roots)
        if primary:
            for arm in ARMS:
                start=time.monotonic()
                params=decode(control/(arm+'.f32'),data(control/'locked.json')[arm])
                read_s=time.monotonic()-start
                val,stay,times=predict(state,dev,keep,params)
                exact(arm,known,labels,val)
                keep_rows(g,keep[0][0],stay,group,arm)
                start=time.monotonic()
                encoded=L.rank_packet(params,state.scale)
                fit_s=time.monotonic()-start
                del params
                name='int8_'+arm.split('_')[0]
                dest=out/(name+'.bin')
                with dest.open('xb') as z:z.write(encoded)
                emit('conversion',arm=arm,read_s=read_s,encode_s=fit_s,sha=L.sha(encoded),**times)
                restored=dest.read_bytes()
                need(encoded==restored,'edited I801 bytes')
                installed(restored,name)
    after,last,times=predict(state,dev,keep)
    need(base==after and retain==last,'base output parity')
    emit('replay',values=after,retention=last,**times)
    D.clean(state,views)

def combine():
    start=time.monotonic()
    state,views,tok,Paths,emit=begin()
    packets=[(Path('runs')/f'{g}-512'/'walsh512.bin').read_bytes() for g in GROUPS[:3]]
    need(all(len(p)==512 for p in packets) and len(set(packets))==3,'wrong program set')
    rs=retention(tok,Paths)
    ref=D.evaluate(state.m,rs)
    emit('stack',groups=GROUPS[:3],sha=[L.sha(p) for p in packets],values=ref)
    seen={}
    def run(seq):
        active=set()
        for op in seq:
            tag=abs(op)
            packet=packets[tag-1]
            if op>0:
                active.add(tag)
                res=D.time_change(state,add=packet)
            else:
                active.remove(tag)
                res=D.time_change(state,remove=packet)
            key=''.join(map(str,sorted(active))) or 'base'
            value=(res['codes'],res['compute'])
            need(value==seen.setdefault(key,value),'unordered removal failed')
            need((res['codes']==L.Q16)==(not active),'no effect')
            emit('transition',op=op,active=key,**res)
        D.clean(state,views)
        need(D.evaluate(state.m,rs)==ref,'stack restoration logits')
    # The second chain directly builds C and BC. Removing C then B tests AB and A.
    run((1,2,3,-1,-2,-3))
    run((3,2,1,-3,-2,-1))
    emit('combined',seconds=time.monotonic()-start,roots=state.roots(),values=ref)
def main(group,size):
    start=time.monotonic()
    need(group in GROUPS and size in L.SIZES,'development groups only')
    out=Path('runs')/f'{group}-{size}'
    out.mkdir()
    state,views,tok,Paths,emit=begin()
    inputs=data('panels.json')
    need(budget(inputs,tok)==data('layout.json'),'input drift')
    fit=blocks(inputs[group],'fit',tok,Paths)
    wh=D.fit(state,fit,group,size,out,emit)
    del fit
    gc.collect()
    emit('locked',group=group,size=size,sha=L.sha(wh[0]),seconds=time.monotonic()-start)
    test(group,size,state,views,wh,tok,Paths,out,emit)
    emit('done',group=group,size=size,roots=state.roots(),seconds=time.monotonic()-start)

if __name__=='__main__':
    if sys.argv[1:]==['stack']:combine()
    else:main(sys.argv[1],int(sys.argv[2]))
