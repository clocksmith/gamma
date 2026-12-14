"""One CPU development cohort. Write binary endpoints before evaluating the new models."""
from pathlib import Path
import gc,json,time,sys,math
import torch as t
import train
import q17_graph as G
import q17_integer as I
import lattice as L
from lattice import sha,need
from batches import SITES,GROUPS,WEIGHT,budget,PIN,message
from precision import FP16,Q16
from direct import evaluate

def js(file):return json.loads(Path(file).read_text())
def lines(file):return [json.loads(v) for v in Path(file).read_text().splitlines()]
def prior(group):
    path=Path('reference')
    receipt=js(path/(group+'.receipt.json'))
    need(receipt['group']==group,'group')
    rows=lines(path/(group+'.trace.jsonl'))
    scores=next(r['scores'] for r in rows if r['event']=='basis')
    trigger=next(r['ordered'] for r in rows if r['event']=='fit' and r['arm']=='svd_lora')
    need(trigger==receipt['arms']['svd_lora']['ordered'] and 0<=trigger<22,'ineligible')
    return scores,trigger

def move(pair,packet,reverse,emit):
    start=time.monotonic()
    changes=pair.change(packet,reverse)
    mid=time.monotonic()
    snapshot=pair.snapshot()
    stop=time.monotonic()
    emit('inverse' if reverse else 'install',change_s=mid-start,check_s=stop-mid,
         total_s=stop-start,changed=changes,sha=snapshot)
    return snapshot

def effects(m,group,out,output,dev,ret,params,emit):
    res={}
    with (out/'eval.jsonl').open('x') as f:
        def check(name,p=None):
            t0=time.monotonic()
            val=evaluate(m,dev,params=p)
            middle=time.monotonic()
            keep=evaluate(m,ret,params=p)
            end=time.monotonic()
            for blocks,values in [(dev,val),(ret,keep)]:
                train.save_rows(f,[r for rs,_ in blocks for r in rs],values,group,name)
            res[name]=(val,keep)
            emit('test',arm=name,dev_s=middle-t0,ret_s=end-middle)
        check('base')
        original=[r['margin'] for r in lines('controls.jsonl') if r['group']==group and r['arm']=='q16']
        need(res['base'][0]==original,'changed original base')
        check('query',params)
        check('only_query',{17:params[17]})
        check('only_output',{23:params[23]})
        need(sha(m.layers[17][G.QNAME])==G.QUERY_FLOAT,'reference moved')
        start=time.monotonic()
        pair=I.deploy(m,output)
        base=pair.snapshot()
        emit('ready',sha=base,seconds=time.monotonic()-start,
             both_codes=sum(v.nbytes for v in pair.q.values()),both_scales=sum(v.nbytes for v in pair.scale.values()),
             both_views=sum(m.layers[s][G.SLOT[s]].nbytes for s in SITES),
             fixed_output_bytes=output.q[17].nbytes+output.scale[17].nbytes+m.layers[17][WEIGHT].nbytes)
        t0=time.monotonic()
        raw=I.encode(params,pair.scale)
        emit('pack',seconds=time.monotonic()-t0,bytes=len(raw),sha=sha(raw))
        with (out/'Q801.bin').open('xb') as file:file.write(raw)
        check('base3')
        check('query3',params)
        params.clear()
        del raw
        packet=(out/'Q801.bin').read_bytes()
        edited=move(pair,packet,False,emit)
        need(all(a!=b for a,b in zip(base[0],edited[0],strict=True)),'inert edit')
        check('integer3')
        del packet
        restored=move(pair,(out/'Q801.bin').read_bytes(),True,emit)
        need(base==restored and output.roots()==Q16,'rollback mismatch')
        check('restored3')
        need(res['base3']==res['restored3'],'post-undo logit mismatch')

def run(group):
    need(group in GROUPS,'development only')
    first,trigger=prior(group)
    data=js('panels.json')
    from run import model,tokenizer,root,initialize,Paths,emit
    need(sha((root/'tokenizer.json').read_bytes())==PIN and budget(data,tokenizer)==js('layout.json'),'vocabulary')
    out=Path('runs')/group
    out.mkdir()
    started=time.monotonic()
    m=initialize()
    m.__class__=G.install(model)
    need(tuple(sha(m.layers[s][WEIGHT].half()) for s in SITES)==FP16,'output')
    output=L.State(m)
    def roots():
        return (sha(m.layers[17][G.QNAME]),*(sha(m.layers[s][WEIGHT]) for s in SITES))
    opening=roots()
    need(opening[0]==G.QUERY_FLOAT,'query')
    emit('start',group=group,trigger=trigger,sha=opening,seconds=time.monotonic()-started)
    fit=train.blocks(data[group],'fit',tokenizer,Paths)
    def record(event,**info):
        if event=='basis':need(info['scores']==first,'different training base')
        emit(event,**info)
    prefixes,initial=G.initializer()(m,fit,record)
    with (out/'fit.jsonl').open('x') as fp:
        pin=train.fit_arm(m,fit,prefixes,group,'svd_lora',initial,out,fp,emit)
    del prefixes,initial,fit
    gc.collect()
    need(roots()==opening,'training mutated the base')
    emit('locked',sha=pin,seconds=time.monotonic()-started)
    params=G.read_fit((out/'svd_lora.f32').read_bytes(),pin)
    dev=train.blocks(data[group],'val',tokenizer,Paths)
    rows=js('retain.json')
    ret=[(rows,Paths([tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in rows]))]
    with t.no_grad():
        effects(m,group,out,output,dev,ret,params,emit)
    emit('done',group=group,seconds=time.monotonic()-started)

if __name__=='__main__':run(sys.argv[1])
