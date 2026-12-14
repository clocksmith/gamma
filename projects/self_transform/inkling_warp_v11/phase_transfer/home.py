"""The 56-code prospective source. No model selection on the assessment features."""
import gc
import sys
import json
from pathlib import Path
import time
import torch as t
import draw
from bitcode import digest_tensor
from panel import IDS as PREVIOUS,question
from layout_head import batches,messages
from extract import ready,hidden
from shell import need
from turns import ARMS,sha
from actor import rows_hash
from bench import loaded,write
import deploy_labeled as pt
import timing
import comparisons as baselines

IDS=PREVIOUS[:56]


def collect(name,rows,tok,model,Paths,emit,repeat=False):
    start=time.monotonic()
    texts=[question(q[2]) for q in rows] if name!='retain' else messages(None,None,'retain')
    total=[]
    for j,(batch,nodes) in enumerate(batches(texts,tok)):
        before=time.monotonic()
        p=Paths(batch)
        need(len(p.ids)==nodes)
        h=hidden(model,p)
        need(h.dtype==t.float and t.isfinite(h).all())
        total.append(h)
        emit('packed',part=name,block=j,n=len(h),nodes=nodes,repeat=repeat,batch=draw.report(batch),
             sha=digest_tensor(h),seconds=time.monotonic()-before)
    values=t.cat(total)
    emit('features',part=name,repeat=repeat,n=len(values),sha=digest_tensor(values),
         bytes=values.nbytes,seconds=time.monotonic()-start)
    return values


def select(head,ids,root,x,y,xv,v,o,out,emit,primary):
    # The earlier campaign decides which of two turn families is the primary one.
    # train_all also logs the first maximum across these families on this source.
    # Never use that latter recommendation to choose a family.
    new=pt.train_all(head,ids,root,x,y,xv,v,o,out,emit)
    locked={**new,'main':primary}
    others=baselines.fit_baselines(head,ids,root,x,y,xv,v,out,emit)
    lanes=timing.calibrate(xv,head,o,out,locked,others)
    files=['frozen.json','other.json','lanes.json']
    record=dict(primary=primary,settings={f:sha((out/f).read_bytes()) for f in files},
                packets={n:sha((out/(n+'.bin')).read_bytes()) for n in ARMS+baselines.ROSTER})
    write(record,out/'selection.json')
    emit('selection_locked',sha=sha((out/'selection.json').read_bytes()))
    return locked,others,lanes


def execute():
    started=time.monotonic()
    baselines.configure()
    t.manual_seed(485)
    eligibility=loaded('eligibility.json')
    prior=loaded('calibration-score.json')
    need(prior['qualifies'] and eligibility['pass'] and prior['meta']['chosen']==eligibility['arm']
         and sha(Path('calibration-score.json').read_bytes())==eligibility['score'])
    primary=eligibility['arm']
    need(primary in ('phase','triple'))
    payload=json.load(sys.stdin)
    detail=payload.pop('metadata')
    roster=payload
    need(detail==loaded('PANEL.json'))
    # Only fit/selection may be referenced before the lock.
    assessment=roster.pop('assess')
    need(len(assessment)==896 and all(q[1] is None and len(q)==3 for q in assessment))
    need(draw.report([[i,t] for i,_,t in assessment])==detail['splits']['assess']['input'])
    remaining={k:[q[0] for q in batch] for k,batch in roster.items()}
    need(set(remaining)=={'fit','select'})
    m,tok,Paths,emit,whole=ready()
    emit('draw',details=detail,arm=primary)
    o=pt.setup_geometry(emit)
    head=m.d['lm_head.weight']
    root=rows_hash(head.view(t.uint16).numpy(),IDS)
    out=Path('runs')
    out.mkdir()
    def current(part,repeat=False):
        return collect(part,roster[part] if part!='retain' else [],tok,m,Paths,emit,repeat)
    def y(part):
        return t.tensor([q[1] for q in roster[part]])
    plan,others,lanes=select(head,IDS,root,current('fit'),y('fit'),current('select'),y('select'),
                            o,out,emit,primary)
    gc.collect()
    need(digest_tensor(head)==whole,'fit changed head')
    roster['assess']=assessment
    ret=current('retain')
    h=current('assess')
    idx=[q[0] for q in assessment]
    pt.full(head,plan,h,ret,current,whole,idx,o,out,emit,started)
    external=timing.controls(head,IDS,root,h,ret,others,out,emit)
    with (out/'controls.jsonl').open('x') as f:
        for n,v in external.items():
            print(json.dumps(dict(arm=n,indices=idx,predicted=v),separators=(',',':')),file=f)
    with (out/'predictions.jsonl').open() as f:
        native={row['arm']:row['predicted'] for row in map(json.loads,f)}
    race=timing.race(h,head,o,out,plan,others,lanes,{**external,**native})
    final=digest_tensor(head)
    need(whole==final)
    emit('complete',root=whole,race=race,primary=primary,sha=final,seconds=time.monotonic()-started)


if __name__=='__main__':
    execute()
