"""One fixed development comparison. Run only after both independent prior receipts verify."""
import gc,json,sys,time
from pathlib import Path
import torch as t
import joint as J,train,lattice
from direct import evaluate
from batches import budget,PIN,message,WEIGHT
from lattice import need,sha

GROUP='binding-S2'
def load(path):
    return json.loads(Path(path).read_text())
def lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]

def run():
    out=Path('records')
    prefix=Path('query-output')
    qrun=prefix/GROUP
    query=load(prefix/(GROUP+'.receipt.json'))
    need(query['group']==GROUP and not query['site_pass'],'not triggered')
    old=lines(prefix/(GROUP+'.trace.jsonl'))
    pin=next(r['init_sha'] for r in old if r['event']=='train')
    start_scores=next(r['scores'] for r in old if r['event']=='basis')
    from run import model,root,tokenizer,initialize,Paths,emit
    data=load('panels.json')
    need(sha((root/'tokenizer.json').read_bytes())==PIN and budget(data,tokenizer)==load('layout.json'),'dataset')
    started=time.monotonic()
    m=initialize()
    m.__class__=J.install(model)
    lattice.State(m)
    def roots():return [sha(m.layers[i][key]) for i,key in J.WEIGHTS]
    entry=roots()
    need(entry[0]==J.query.QUERY_FLOAT,'query changed')
    emit('start',group=GROUP,roots=entry)
    fit=train.blocks(data[GROUP],'fit',tokenizer,Paths)
    prepare,train_arm=J.prepare_and_fit()
    prefixes,initial,baseline=prepare(m,fit,emit)
    need(sha(train.packed(baseline))==pin,'initial query gradient changed')
    emit('matched',query_initial=pin)
    with (out/'fit.jsonl').open('x') as f:
        endpoint=train_arm(m,fit,prefixes,GROUP,'svd_lora',initial,out,f,emit)
    emit('locked',sha=endpoint,elapsed=time.monotonic()-started)
    raw=(out/'joint.f32').read_bytes()
    need(sha(raw)==endpoint,'endpoint hash')
    joint=J.decode(raw)
    original=J.query.read_fit((qrun/'svd_lora.f32').read_bytes(),query['adapter_sha'])
    diagnostics={'query_init':baseline[17],'query_final':original[17],
                 'split_init':initial[J.SLOTS[0]],'split_final':joint[J.SLOTS[0]]}
    check_scores=[]
    with (out/'local.jsonl').open('x') as fp:
        for idx,((rows,p),pre) in enumerate(zip(fit,prefixes,strict=True)):
            m.recorder=J.Recorder(p.ends,diagnostics)
            check_scores.extend(train.forward(m,p,prefix=pre).tolist())
            need(len(m.recorder.calls)==3,'recurrent count')
            for j,obs in enumerate(m.recorder.calls,1):
                print(json.dumps(dict(batch=idx,ids=[r['id'] for r in rows],use=j,arms=obs),allow_nan=False),file=fp)
            m.recorder=None
    need(check_scores==start_scores,'original margins')
    train.clear(m)
    del prefixes,initial,baseline,fit
    gc.collect()
    emit('local_done',elapsed=time.monotonic()-started)
    dev=train.blocks(data[GROUP],'val',tokenizer,Paths)
    retention=load('retain.json')
    ret=[(retention,Paths([tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in retention]))]
    def drop(site):return {k:v for k,v in joint.items() if k!=site}
    with (out/'eval.jsonl').open('x') as f:
        for tag,adapter in [('base',None),('joint',joint),('drop_query',drop('query17')),
                           ('drop_output',drop('output17')),('recurrent_only',drop('output23'))]:
            start=time.monotonic()
            for items in (dev,ret):
                val=evaluate(m,items,params=adapter)
                train.save_rows(f,[r for batch,p in items for r in batch],val,GROUP,tag)
            emit('eval',arm=tag,seconds=time.monotonic()-start)
    need(roots()==entry,'original changed')
    emit('complete',seconds=time.monotonic()-started,roots=entry)

if __name__=='__main__':
    with t.no_grad():run()
