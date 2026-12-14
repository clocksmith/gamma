"""Registered seven-bit direct rendering. Replay both full reference trajectories."""
import gc,os,sys,weakref,json
from pathlib import Path
import numpy as np
import torch as t
import measure,stream12,peft_session as ps,learn_seq as learn
from run_precision import read,panel,analyze,NOW
from split_forward import route,trajectory,changes
from functions_data import supports
from read_cases import need,pin
from program12 import PIN,anchors
from live_menu import menu
from corpus import TK,digest
from cells_range import enum,good
from enumerate_codes import G
from directory import Bank
import expect as ex
import precision_math as pm

OUT=Path('band-run')
OLD=Path('precision-run')
BEFORE=Path('split-run')


def direct(original,arm,plan):
    # Intended seven-bit numerical spelling without the final BF16 swap.
    y=np.empty_like(original)
    ix,jy=ex.columns(0)
    lookup=enum(7)[1]
    for lo in range(0,len(y),48):
        piece=original[lo:lo+48]
        nr=lookup[piece.view('u4')>>16]
        z,r=nr[:,:,0].copy(),nr[:,:,1]
        if arm=='A':
            need(len(plan)==1 and plan[0].axis==0,'pair')
            ex.group(z,np.ones_like(piece,dtype=bool),plan[0],lo)
        else:
            need(arm=='Q','adapter')
            z+=ex.nearest(ex.product(plan,lo,len(z)))
        need(good(7,z,r).all(),'live range')
        inner=((z*128+r)/(G*128)).astype('f4')
        if arm=='A':
            inner.reshape(len(z),8,3,128)[:,:,2]=piece.reshape(len(z),8,3,128)[:,:,2]
        y[lo:lo+len(z)]=inner
    return y


def project(data,arm,inputs,packets,record):
    plan=ex.spec(arm,packets)
    previous=read(OLD/(arm+'-projection.json'))
    products={}
    target={}
    for k,w in data.items():
        rows=[(step,x) for step,(site,x) in zip(pm.STEPS,inputs,strict=True) if k==site]
        history=previous[str(k)]
        need([(step,pm.sha(x)) for step,x in rows]==[(p['step'],p['sha']) for p in history['input']],'inputs')
        delta,drop=pm.intended(w,arm,plan[k])
        aim=t.from_numpy(w).double()+t.from_numpy(delta)
        target[k]=aim.float()
        need(pm.sha(target[k])==history['methods']['target']['digest'],'FP32 reference')
        y=direct(w,arm,plan[k])
        changed=int((w.view('u4')!=y.view('u4')).sum())
        digest=pm.sha(y)
        need([digest,changed]==record['oracle'][str(k)]['outputs'][arm],'Mac image')
        skip=pm.materialize(w,delta,arm,plan[k],'s23')
        altered=skip.view('u4')!=y.view('u4')
        err=t.from_numpy(y).double()-t.from_numpy(w).double()-t.from_numpy(delta)
        hold=t.from_numpy(np.where(drop,err.numpy(),0.))
        calls={}
        for step,x in rows:
            actual=x@t.from_numpy(y).T
            difference=x.double()@err.T
            exception=x.double()@hold.T
            calls[step]=dict(matrix=pm.stats(difference),product=pm.stats(actual.double()-x.double()@aim.T),
                     old_eligible=pm.stats(difference-exception),old_excluded=pm.stats(exception),y_sha=pm.sha(actual))
        obs=dict(digest=digest,calls=calls,weight=pm.stats(err),changed=changed,
            altered_on_old=int((altered&~drop).sum()),altered_on_excluded=int((altered&drop).sum()))
        products[k]=dict(input=history['input'],prior_excluded=int(drop.sum()),methods=dict(direct=obs))
    return products,target


def evaluate(arm,serve,packets,reference,rows,inputs,contexts):
    arrays=serve.rt.matrices
    probes=read(OLD/(arm+'-results.json'))['panels']['target']
    benchmark=read(OLD/(arm+'-target.private'))
    path,decisions=route(rows,benchmark)
    products,targets=project(arrays,arm,inputs,packets,reference)
    saved=[weakref.ref(x) for x in targets.values()]
    charged=sum(x.nbytes for x in targets.values())
    with pm.tap(serve.read,alternate=targets):
        ideal=panel(serve,*contexts)
        scores=trajectory(serve,path)
    del targets
    gc.collect()
    need(all(r() is None for r in saved) and anchors(arrays)==serve.rt.root,'released temporary')
    need(all(pm.sha(v)==probes[k]['sha'] for k,v in ideal.items()),'reference panel')
    goal=changes(scores,scores,decisions)
    need(goal==read(BEFORE/(arm+'-trajectory.json'))['variants']['target'] and
         pin(benchmark)==probes['generation'],'reference replay')
    ps.record(OUT/(arm+'-projection.json'),products)
    start=NOW()
    use=tuple(packets[k] for k in ('ABC' if arm=='A' else 'Q'))
    state=Bank(arrays,use)
    prepared=NOW()
    install=state.move(arm)
    entered=NOW()
    try:
        need(state.report==reference['report'] and install==reference['path'][0],'stored directory and first write')
        need(all(q.data_ptr()==state.data[k].ctypes.data for k,q in serve.read.layers.items()),'live pointers')
        product=pm.certify(arrays,inputs,products,'direct')
        raw=panel(serve,*contexts)
        v=analyze(raw,ideal)
        matched=changes(trajectory(serve,path),scores,decisions)
        ids,work=serve.generate(rows,())
        v['agreement']={k:dict(same=sum(a==b for a,b in zip(s,benchmark[k])),
                 compared=min(len(s),len(benchmark[k])),total=max(len(s),len(benchmark[k]))) for k,s in ids.items()}
    finally:
        revert=NOW()
        undo=state.move('')
        end=NOW()
        need(undo==reference['path'][1] and state.live==serve.rt.root,'clean return')
    tag=arm+'-direct'
    ps.record(OUT/(tag+'.private'),ids)
    ps.record(OUT/(tag+'.json'),dict(arm=tag,work=work))
    ps.record(OUT/(arm+'-trajectory.json'),dict(positions=len(decisions),reference=goal,actual=matched))
    ps.record(OUT/(arm+'-results.json'),dict(**v,install=install,undo=undo,report=state.report,target_bytes=charged,
              output=work['output_ids'],product_check=product,register_s=prepared-start,apply_s=entered-prepared,
              rollback_s=end-revert,s=end-start))
    learn.event('generation',arm=arm,positions=len(decisions),elapsed_s=end-start)


def run():
    from run import model,initialize,root,tokenizer
    need(t.get_num_threads()==6 and sys.argv[1:]==['--direct'],'host')
    need(not Path('bank/test.csv').exists() and digest((root/'manifest.json').read_bytes())==PIN.hex()
        and digest((root/'tokenizer.json').read_bytes())==TK,'files')
    t.set_grad_enabled(False)
    saved=[json.loads(line) for line in Path('bands/matrices.jsonl').read_text().splitlines()]
    need([s['menu'] for s in saved]==['learned','mixed','heavy','Q'],'fixed order')
    header=read(OLD/'open.json')
    packets=menu(Path('functions-run'),'images.json')
    _,cases,proof=supports(tokenizer)
    need(read('functions.json')==proof,'records')
    rows=cases['base']
    prompts=[rows[k] for k in sorted(rows,key=lambda k:(len(rows[k]),k))]
    cue=rows['paddle']+tokenizer.encode('fn paddle(a',add_special_tokens=False).ids
    contexts=prompts,cue,[x[2] for x in measure.keep(tokenizer)]
    need(pin(contexts)==header['sequences'],'prompts')
    start=NOW()
    m=initialize()
    rt=learn.setup(m,model,os.environ['LIFT'])
    serve=stream12.Run(m,model,rt)
    full=learn.stamp(m)
    need(len(m.d)==822 and full==header['model'] and rt.root==header['root'],'original')
    inputs=[]
    with pm.tap(serve.read,record=inputs):
        untouched=serve.full(prompts)
    base=panel(serve,*contexts)
    first=analyze(base,base)
    need(pm.sha(untouched)==pm.sha(base['requests']) and first==header['base'],'same calls')
    ps.record(OUT/'open.json',dict(model=full,root=rt.root,base=first,sequences=pin(contexts),
              threads=t.get_num_threads(),torch=t.__version__,s=NOW()-start))
    learn.event('open',whole=full)
    for arm,record in (('A',saved[0]),('Q',saved[-1])):
        evaluate(arm,serve,packets,record,rows,inputs,contexts)
    learn.stable(m,rt)
    last=analyze(panel(serve,*contexts),base)
    whole=learn.stamp(m)
    need(whole==full and rt.root==anchors(rt.matrices) and first==last,'final hashes')
    ps.record(OUT/'close.json',dict(whole=whole,root=rt.root,base=last,n=len(m.d),peak_kib=ps.peak(),s=NOW()-start))
    learn.event('closed',whole=whole)


if __name__=='__main__':run()
