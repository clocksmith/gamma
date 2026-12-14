"""Run actual fixed-point splits on the resident checkpoint after the primary test."""
from __future__ import annotations
import gc,json,os,sys,weakref
from pathlib import Path
import torch as t
import numpy as np
from run_precision import panel,analyze,NOW,read
from program12 import PIN,anchors
import stream12,measure,peft_session as ps,learn_seq as learn
from functions_data import supports
from read_cases import need,pin
from corpus import digest,TK
from live_menu import menu
import precision_math as pm
import expect as ex
from site_runtime import Sites
from grid import image,Coarse,CODES

STAGE=Path('split_bits')
OUT=Path('split-run')
OLD=Path('precision-run')


def project(original,inputs,arm,packets,earlier,verified):
    """No copy of the original matrix is passed to the writer."""
    targets,products={},{}
    plan=ex.spec(arm,packets)
    need(tuple(k for k,_ in inputs)==pm.bp.TRACE,'call schedule')
    for site,raw in original.items():
        change,excluded=pm.intended(raw,arm,plan[site])
        true=t.from_numpy(raw).double()+t.from_numpy(change)
        targets[site]=true.float()
        history=earlier[str(site)]
        need(pm.sha(targets[site])==history['methods']['target']['digest'],'target')
        data=[(step,x) for step,(j,x) in zip(pm.STEPS,inputs,strict=True) if site==j]
        need([(step,pm.sha(x)) for step,x in data]==[(v['step'],v['sha']) for v in history['input']],'same inputs')
        aim={step:x.double()@true.T for step,x in data}
        old=pm.materialize(raw,change,arm,plan[site],'s23')
        need(pm.sha(old)==history['methods']['s23']['digest'],'previous skip rule')
        bank={}
        for label in CODES:
            actual=image(raw,label,arm,plan[site])
            digest=pm.sha(actual)
            count=int((raw.view('u4')!=actual.view('u4')).sum())
            need([digest,count]==verified[label,arm]['expected'][str(site)],'reproduce matrix')
            mod=actual.view('u4')!=old.view('u4')
            error=t.from_numpy(actual).double()-t.from_numpy(raw).double()-t.from_numpy(change)
            select=t.from_numpy(np.where(excluded,error.numpy(),0.))
            calls={}
            for step,x in data:
                a=x.double()@error.T
                q=x.double()@select.T
                y=x@t.from_numpy(actual).T
                calls[step]=dict(matrix=pm.stats(a),old_eligible=pm.stats(a-q),old_excluded=pm.stats(q),
                                 product=pm.stats(y.double()-aim[step]),y_sha=pm.sha(y))
            bank[label]=dict(digest=digest,calls=calls,weight=pm.stats(error),changed=count,
                            altered_on_old=int((mod&~excluded).sum()),altered_on_excluded=int((mod&excluded).sum()))
            del actual
        products[site]=dict(input=history['input'],methods=bank,prior_excluded=int(excluded.sum()))
    return products,targets


def route(rows,answers):
    from run import Paths
    keys=sorted(rows)
    p=Paths([rows[k]+answers[k][:-1] for k in keys])
    select=[]
    ids=[]
    for k,last in zip(keys,p.ends,strict=True):
        path=t.where(p.dist[last]>=0)[0].tolist()
        choices=path[len(rows[k])-1:]
        need(len(choices)==len(answers[k]),'next positions')
        for j,v in enumerate(choices):
            prior=[p.ids[r] for r in t.where(p.dist[v]>=0)[0].tolist()]
            need(prior==rows[k]+answers[k][:j],'causal prefix')
        select.extend(choices)
        ids.extend(answers[k])
    p.ends=select
    return p,ids


def trajectory(serve,p):
    serve.set((),False)
    try:
        serve.m.conv=p.conv
        serve.m.dist=p.dist
        return serve.forward(p.ids,p.ends)
    finally:serve.clear()


def changes(z,reference,ids):
    need(z.shape==reference.shape==(len(ids),200058),'vocabulary')
    choices=z.argmax(1).tolist()
    baseline=reference.argmax(1).tolist()
    return dict(sha=pm.sha(z),vs=pm.sha(reference),choice_sha=pin(choices),reference_sha=pin(baseline),
                truth_sha=pin(ids),changed=[j for j,(a,b) in enumerate(zip(choices,baseline,strict=True)) if a!=b],
                replay=[j for j,(a,b) in enumerate(zip(choices,ids,strict=True)) if a!=b],
                errors=[pm.stats(z[j].double()-ref.double()) for j,ref in enumerate(reference)])


def run():
    from run import model,initialize,root,tokenizer
    need(t.get_num_threads()==6 and sys.argv[1:]==['--compare'],'host')
    need(not Path('bank/test.csv').exists() and digest((root/'manifest.json').read_bytes())==PIN.hex()
         and digest((root/'tokenizer.json').read_bytes())==TK,'input')
    t.set_grad_enabled(False)
    hist=[json.loads(l) for l in (STAGE/'matrices.jsonl').read_text().splitlines()]
    live={(r['label'],r['arm']):r for r in hist[1:]}
    meta=read(OLD/'open.json')
    _,cases,manifest=supports(tokenizer)
    need(manifest==read('functions.json'),'same prompts')
    rows=cases['base']
    prompts=[rows[k] for k in sorted(rows,key=lambda k:(len(rows[k]),k))]
    sense=rows['paddle']+tokenizer.encode('fn paddle(a',add_special_tokens=False).ids
    contexts=(prompts,sense,[a[2] for a in measure.keep(tokenizer)])
    need(pin(contexts)==meta['sequences'],'order')
    packets=menu(Path('functions-run'),'images.json')
    need(all(hist[0]['packets'][k]==digest(packets[k]) for k in packets),'menu')
    begin=NOW()
    m=initialize()
    rt=learn.setup(m,model,os.environ['LIFT'])
    serve=stream12.Run(m,model,rt)
    full=learn.stamp(m)
    need(len(m.d)==822 and full==meta['model'] and rt.root==hist[0]['origin']==meta['root'],'base')
    inputs=[]
    with pm.tap(serve.read,record=inputs):
        observed=serve.full(prompts)
    first=panel(serve,*contexts)
    need(pm.sha(observed)==pm.sha(first['requests']) and analyze(first,first)==meta['base'],'unchanged observations')
    ps.record(OUT/'open.json',dict(root=rt.root,model=full,base=meta['base'],sequences=pin(contexts),
               threads=t.get_num_threads(),torch=t.__version__,seconds=NOW()-begin))
    learn.event('open',whole=full)
    for arm in ('A','Q'):
        labels=read(OLD/(arm+'-results.json'))['panels']
        target=labels['target']
        old=read(OLD/(arm+'-projection.json'))
        products,targets=project(rt.matrices,inputs,arm,packets,old,live)
        charge=sum(x.nbytes for x in targets.values())
        benchmark=read(OLD/(arm+'-target.private'))
        path,decisions=route(rows,benchmark)
        refs=[weakref.ref(x) for x in targets.values()]
        with pm.tap(serve.read,alternate=targets):
            expected=panel(serve,*contexts)
            logits=trajectory(serve,path)
        del targets
        gc.collect()
        need(all(ref() is None for ref in refs) and anchors(rt.matrices)==rt.root,'temporary lifetime')
        need(all(pm.sha(v)==target[k]['sha'] for k,v in expected.items()),'target logits')
        need(pin(benchmark)==target['generation'],'matched generation reference')
        variants={'target':changes(logits,logits,decisions),
                 'base':changes(trajectory(serve,path),logits,decisions)}
        os.environ['SMALL']=str(Path(os.environ['IMAGES'])/'prior.so')
        skip=Sites(rt.matrices,0)
        require_install=skip.move((packets[arm],))
        try:
            need(require_install==labels['s23']['move'],'skip deployment')
            variants['skip']=changes(trajectory(serve,path),logits,decisions)
        finally:
            need(skip.move(())==labels['s23']['undo'],'skip removal')
        ps.record(OUT/(arm+'-projection.json'),products)
        learn.event('products',arm=arm,target_bytes=charge)
        records={}
        for label in CODES:
            tag=arm+'-'+label
            state=Coarse(rt.matrices,label,packets[arm])
            visit=live[label,arm]
            start=NOW()
            install=state.move((packets[arm],))
            installed=NOW()
            try:
                need(install==visit['live'] and all(q.data_ptr()==state.data[k].ctypes.data
                        for k,q in serve.read.layers.items()),'installation')
                checks=pm.certify(state.data,inputs,products,label)
                raw=panel(serve,*contexts)
                variants[label]=changes(trajectory(serve,path),logits,decisions)
                v=analyze(raw,expected)
                ids,cost=serve.generate(rows,())
                ps.record(OUT/(tag+'.private'),ids)
                ps.record(OUT/(tag+'.json'),dict(arm=tag,work=cost))
                v['agreement']={k:dict(same=sum(a==b for a,b in zip(seq,benchmark[k])),
                               compared=min(len(seq),len(benchmark[k])),total=max(len(seq),len(benchmark[k])))
                               for k,seq in ids.items()}
                if label=='b7':
                    prior=labels['reverse']
                    need(all(v[k]==prior[k] for k in ('requests','cue','facts')) and
                         cost['output_ids']==prior['generation'],'seven-bit control')
            finally:
                revert=NOW()
                removal=state.move(())
                end=NOW()
                need(removal==visit['undo'] and state.current==rt.root,'restore')
            records[label]=dict(**v,output=cost['output_ids'],install=install,undo=removal,product_check=checks,
                                time_s=end-start,apply_s=installed-start,undo_s=end-revert)
            learn.event('decode',tag=tag,s=end-start)
        ps.record(OUT/(arm+'-trajectory.json'),dict(nodes=len(path.ids),positions=len(decisions),variants=variants))
        del logits,path
        ps.record(OUT/(arm+'-results.json'),dict(owner_bytes=meta['live_bytes'],target_bytes=charge,panels=records))
    learn.stable(m,rt)
    whole=learn.stamp(m)
    last=analyze(panel(serve,*contexts),first)
    need(whole==full and last==meta['base'] and anchors(rt.matrices)==rt.root,'final')
    ps.record(OUT/'close.json',dict(whole=whole,root=rt.root,base=last,n=len(m.d),peak_kib=ps.peak(),s=NOW()-begin))
    learn.event('closed',whole=whole)


if __name__=='__main__':run()
