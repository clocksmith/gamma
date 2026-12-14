"""Fit the entire closed 492-byte menu before running any development generation."""
from pathlib import Path
import os,sys,time,json,gc
import torch as t
import group_ops as g
import backprop as bp
import target_loss as cost
import peft_session as ps
import stream12,measure
from learn_seq import stable,shared,write,event,stamp
from read_cases import need
from functions_data import supports
from corpus import TK,digest
from micro_pair import Runtime,PAIRS,DROP,ablate,SIZE
from micro_fit import Fit
from micro_lowrank import CODES,Adapter,unpack

HERE=Path('micro-run')
TRAIN=(*CODES,*PAIRS)
NOW=time.perf_counter


def read(p):return json.loads(Path(p).read_bytes())


def learn(m,rt,rows,name,start,grads):
    from run import model
    model.guard(32)
    stable(m,rt)
    tick=NOW()
    if name in PAIRS:
        fit=Fit(start,name)
        fit.start(m,grads)
    else:fit=Adapter(start,name)
    training=[]
    obj=cost.objective(m)
    for epoch in (1,2,3):
        for group in cost.order(rows,epoch):
            model.guard(32)
            t0=NOW()
            step=len(training)
            tree,labels,n=cost.trace(group)
            args=(tree,lambda h:obj(h,labels),step)
            r=fit.update(m,rt,*args) if name in PAIRS else fit.update(m,*args)
            stable(m,rt)
            r.update(epoch=epoch,step=step,n=n,ids=[q['case'] for q in group],
                     s=NOW()-t0,nodes=len(tree.ids),peak_kib=ps.peak())
            training.append(r)
            event('update',arm=name,**r)
    need(len(training)==24,'steps')
    work=NOW()-tick
    blob=fit.packet()
    need(len(blob)==SIZE,'budget')
    receipt=write(HERE,name,blob)
    packet=(HERE/(name+'.bin')).read_bytes()
    need(packet==blob,'packet storage')
    if name in PAIRS:
        check=fit.compare(rt)
        check['start']=fit.start_check
        note=rt.move([packet])
        try:score=cost.fit_results(m,rows)
        finally:rt.move([])
        need(note['states']==check['entry']['states'],'training image')
    else:
        check=fit.compare()
        hooks=[unpack(packet)]
        score=cost.fit_results(m,rows,hooks)
    stable(m,rt)
    total=NOW()-tick
    ps.record(HERE/(name+'-fit.json'),dict(packet=receipt,steps=training,fit=score,checks=check,work=work,total_s=total))
    event('fit',arm=name,loss=score['loss'],hits=score['hits'],n=score['n'],s=total)


def train(m,rt,rows):
    start,grads=shared(m,rt,rows,HERE)
    for label in TRAIN:
        try:learn(m,rt,rows,label,start,grads)
        except OverflowError as exc:
            need(label in PAIRS and not rt.active and rt.root==rt.sha,'overflow')
            ps.record(HERE/(label+'-failed.json'),dict(arm=label,why=str(exc)))
            event('disqualified',arm=label,why='overflow')
        gc.collect()
    if (HERE/'combined-fit.json').exists():
        for label,mode in DROP.items():
            write(HERE,label,ablate((HERE/'combined.bin').read_bytes(),mode))
    stable(m,rt)


def run():
    from run import model,root,initialize,tokenizer
    need(sys.argv[1:]==['--fit'] and t.get_num_threads()==6,'explicit launch')
    need(digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==g.PIN.hex(),'identity')
    rows,requests,meta=supports(tokenizer)
    need(meta==read('functions.json'),'inputs')
    ref=read('functions-run/closing.json')
    keep=measure.keep(tokenizer)
    t.set_grad_enabled(False)
    start=NOW()
    m=initialize()
    matrices=bp.bind(m,model,os.environ['LIFT']).matrices
    rt=Runtime(matrices,os.environ['LIFT'])
    serve=stream12.Run(m,model,rt)
    ready=NOW()
    stable(m,rt)
    full=stamp(m)
    need(full==ref['whole'] and rt.root==ref['root'],'root')
    original=serve.facts(keep)
    need(original['sha']==ref['facts']['sha'],'base logits')
    ps.record(HERE/'opening.json',dict(full=full,root=rt.root,load=ready-start,parity=serve.parity(keep),
                torch=t.__version__,threads=t.get_num_threads(),facts=original))
    event('open',whole=full,load=ready-start)
    train(m,rt,rows)
    gc.collect()
    event('fitted',s=NOW()-start)
    for name in ('base',*TRAIN,*DROP):
        if (HERE/(name+'-failed.json')).exists() or name in DROP and not (HERE/'combined-fit.json').exists():continue
        tick=NOW()
        stable(m,rt)
        hooks=()
        action={}
        try:
            if name!='base':
                blob=(HERE/(name+'.bin')).read_bytes()
                attach=NOW()
                if name in CODES:hooks=[unpack(blob)]
                else:action['install']=rt.move([blob])
                action['attach_s']=NOW()-attach
                action['live']=sum(v.nbytes for h in hooks for pair in h.values() for v in pair)
            facts=serve.facts(keep,hooks)
            parity=serve.parity(keep,hooks)
            ids,work=serve.generate(requests['base'],hooks)
            ps.record(HERE/(name+'.private'),ids)
        except OverflowError as exc:
            need(name in DROP and not rt.active,'unanticipated overflow')
            ps.record(HERE/(name+'-failed.json'),dict(arm=name,why=str(exc)))
            continue
        finally:
            serve.release()
            at=NOW()
            hooks=()
            if rt.active:action['undo']=rt.move([])
            action['detach_s']=NOW()-at
        stable(m,rt)
        need(rt.root==g.anchors(matrices),'live hash')
        out=dict(arm=name,facts=facts,parity=parity,work=work,action=action,root=rt.sha,elapsed_s=NOW()-tick)
        ps.record(HERE/(name+'.json'),out)
        event('generated',arm=name,s=out['elapsed_s'],site=rt.sha)
    leave=serve.facts(keep)
    whole=stamp(m)
    need(full==whole and original['sha']==leave['sha'] and rt.root==g.anchors(matrices),'whole return')
    result=dict(root=rt.root,whole=whole,facts=leave,elapsed_s=NOW()-start,peak=ps.peak())
    ps.record(HERE/'closing.json',result)
    event('close',s=result['elapsed_s'],whole=whole)


if __name__=='__main__':run()
