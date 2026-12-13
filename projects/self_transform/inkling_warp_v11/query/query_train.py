"""Query intervention on the five eligible development groups only."""
import gc,json,sys,time
from pathlib import Path
import torch as t
import numpy as np
import qr
from qr import require
import query_window as local
import query_fit as opt
import window
from train_five import data,blocks,FP16,State,SITES,WEIGHT,PIN,GROUPS,retention,save,flatten

MODES=('integer','lora','angles')
SIZES=dict(integer=448,lora=86016,angles=6144)

def array_bytes(a):return bytes(qr.buf(a.contiguous()))

def encode(mode,param,live):
    if mode=='integer':return qr.packet(live.base,param)
    if mode=='angles':return array_bytes(param)
    require(mode=='lora','unexpected endpoint')
    return array_bytes(param[0])+array_bytes(param[1])

def decode(mode,blob,live):
    if mode=='integer':
        qr.parse(live.base,blob)
        return None
    if mode=='activation':
        return mode,qr.parse(live.base,blob)
    require(mode in ('lora','angles') and len(blob)==SIZES[mode],'size')
    numbers=t.frombuffer(bytearray(blob),dtype=t.float32)
    require(t.isfinite(numbers).all(),'invalid setting')
    if mode=='angles':
        require(numbers.abs().max()<=opt.ANGLE,'angle bounds')
        return mode,numbers
    half=4*qr.WIDTH
    return mode,(numbers[:half].view(4,qr.WIDTH),numbers[half:].reshape(qr.OUTPUT,4))

def fidelity(live,blob):
    """Compare the exact stored step with the ideal rational map at the same angles."""
    require(live.current is None,'need resting query')
    signs=qr.parse(live.base,blob)
    dist=mag=base=0.;worst=0.
    for i,j in qr.tiles():
        src=live.q[i:j]
        scale=live.scale[i:j].double()
        z=signs[i:j].double().reshape(-1,1)
        new=qr.step(src,z)[0]
        x,y=src.double().unbind(1)
        target=t.stack((-2*z*z*x-32*z*y,-2*z*z*y+32*z*x),1)/257
        ideal=target*scale
        error=(new-src.int()).double()*scale-ideal
        dist+=float(error.square().sum())
        mag+=float(ideal.square().sum())
        base+=float((src.double()*scale).square().sum())
        worst=max(worst,float(error.abs().max()))
    return dict(rounding_error=dist**.5,ideal=mag**.5,base=base**.5,max_abs=worst)

def fit(api,live,cache,mode,dest,emit):
    full,compact,y=cache
    start=time.monotonic()
    require(live.current is None and live.hashes()==(live.base,live.compute),'active program')
    setting=blob=None
    param=np.zeros(qr.PAIRS,dtype=np.int64) if mode=='integer' else None
    for step in range(25):
        before=time.monotonic()
        z,g,projected=compact.scores(api,live.m,setting,grad=True)
        derivative=time.monotonic()-before
        if mode=='integer':
            undo=live.move(blob,True) if blob is not None else None
            table=opt.table(live,compact.q,g)
            param,detail=opt.sweep(z,y,table,param,step)
            blob=encode(mode,param,live)
            detail.update(apply=live.move(blob),undo=undo)
        elif mode=='angles':
            if param is None:param=t.zeros(qr.PAIRS)
            param,detail=opt.angles(z,y,projected,g,param)
            setting=mode,param
        elif mode=='lora':
            if param is None:param=opt.seed(g)
            param,detail=opt.local.continuous(z,y,compact.q,g,param)
            setting=mode,param
        else:raise ValueError(mode)
        emit('update',arm=mode,step=step,scores=z.tolist(),derivative_s=derivative,
             seconds=time.monotonic()-before,**opt.local.losses(z,y),**detail)
    blob=encode(mode,param,live)
    require(len(blob)==SIZES[mode],'serialization')
    source=dest/(mode+'.bin')
    with source.open('xb') as f:f.write(blob)
    payload=source.read_bytes()
    require(payload==blob,'save error')
    final_setting=decode(mode,payload,live)
    final_short=compact.scores(api,live.m,final_setting)
    result=local.full_scores(api,live.m,full,final_setting)
    error=window.compare(final_short,result)
    undo=live.move(payload,True) if mode=='integer' else None
    require(live.current is None and live.hashes()==(live.base,live.compute),'final inverse')
    emit('endpoint',arm=mode,scores=result.tolist(),seconds=time.monotonic()-start,
         sha=qr.sha(blob),size=len(blob),undo=undo,gap=error,**opt.local.losses(result,y))
    return qr.sha(blob)

def read(m,batches,setting):
    require(m.q_setting is None,'unexpected intervention')
    try:
        m.q_setting=setting
        return [v for _,p in batches for v in p.margins(m,[]).tolist()]
    finally:
        m.q_setting=None
        m.active=[]

def evaluate(m,live,order,dev,stay,dest,write):
    seals=data(dest/'locked.json')
    record={}
    for arm in ('qbase',*order,'activation','restored'):
        first=time.monotonic()
        apply=undo=setting=None
        if arm not in ('qbase','restored'):
            tag='integer' if arm=='activation' else arm
            blob=(dest/(tag+'.bin')).read_bytes()
            require(seals[tag]==qr.sha(blob),'wrong file')
            setting=decode(arm,blob,live)
            if arm=='integer':apply=live.move(blob)
        dev_start=time.monotonic()
        val=read(m,dev,setting)
        keep_start=time.monotonic()
        keep=read(m,stay,setting)
        end=time.monotonic()
        if arm=='integer':undo=live.move(blob,True)
        require(live.hashes()==(live.base,live.compute) and live.current is None,'rollback')
        write('evaluation',arm=arm,dev_s=keep_start-dev_start,keep_s=end-keep_start,
              apply=apply,undo=undo,seconds=time.monotonic()-first,val=val,keep=keep)
        record[arm]=val+keep
    require(record['qbase']==record['restored'],'fresh replay')

def run(group):
    from run import model,initialize,tokenizer,root,Paths,emit
    require(group in GROUPS,'unknown roster')
    start=time.monotonic()
    require(qr.sha((root/'tokenizer.json').read_bytes())==PIN,'tokenizer')
    expected=data('pins.json')['base']
    m=initialize()
    m.__class__=local.install(model)
    require(tuple(qr.sha(qr.buf(m.layers[s][WEIGHT].half())) for s in SITES)==FP16,'other sites')
    reference=State(m)
    others=reference.roots()
    live=qr.Query(m)
    require((live.original,live.half,live.base,live.compute)==tuple(expected[k] for k in ('raw','half','codes','compute')),'query lattice')
    dest=Path('runs')/group
    dest.mkdir()
    k=GROUPS.index(group)%3
    order=MODES[k:]+MODES[:k]
    emit('start',group=group,order=order,others=others,base=live.base,compute=live.compute,
         code_bytes=live.q.nbytes,scale_bytes=live.scale.nbytes,view_bytes=live.view.nbytes)
    panel=data('panels.json')[group]
    train=blocks(panel,'fit',tokenizer,Paths)
    cache=local.capture(model,m,train,emit)
    with (dest/'fits.jsonl').open('x') as log:
        def fitted(event,**fields):
            if event=='endpoint':
                save(log,group,fields['arm'],'fit',flatten(train),fields['scores'])
            if event=='cache_base':
                save(log,group,'qbase','fit',flatten(train),fields['scores'])
                return
            emit(event,**fields)
        fitted('cache_base',scores=local.full_scores(model,m,cache[0]).tolist())
        sha={arm:fit(model,live,cache,arm,dest,fitted) for arm in order}
    with (dest/'locked.json').open('x') as f:print(json.dumps(sha,sort_keys=True),file=f)
    emit('locked',sha=qr.sha((dest/'locked.json').read_bytes()),seconds=time.monotonic()-start,
         **fidelity(live,(dest/'integer.bin').read_bytes()))
    del cache,train
    gc.collect()
    dev=blocks(panel,'val',tokenizer,Paths)
    stay=retention(tokenizer,Paths)
    with (dest/'results.jsonl').open('x') as log:
        def write(event,**fields):
            for split,rows in (('val',dev),('keep',stay)):
                save(log,group,fields['arm'],split,flatten(rows),fields[split])
            emit(event,**fields)
        evaluate(m,live,order,dev,stay,dest,write)
    require(reference.roots()==others,'other projections')
    emit('done',group=group,roots=live.hashes(),others=others,seconds=time.monotonic()-start)

if __name__=='__main__':run(sys.argv[1])
