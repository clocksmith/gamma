"""A closed class of five students, with separate solo and joint exposures."""
from __future__ import annotations
import gc,hashlib,json,os,sys,math
from pathlib import Path
import torch as t
import backprop as bp
import group_ops as gs
import group_fit
import compact
import measure
import peft_session as ps
import learn_seq as ls
import target_loss as cost
from learn_seq import stable,event,NOW
from run_policy import PolicyStream,SITE
from policy_data import inputs,TK,digest,LIMIT
from read_cases import need,pin

OUT=Path('enacted')
CONTROL=Path('policies-run')
ARMS=('q2','fwht','shift','real','sibling')
REMOVALS=tuple(ls.DROP)
APPLIED=('shift','real','sibling',*REMOVALS)


def read(p):return json.loads(Path(p).read_bytes())


def fit(m,rt,skill,rows):
    from run import model
    need(len(rows)==16 and all(r['case'].startswith(skill+'-FIT-') for r in rows),'examples')
    out=OUT/skill
    out.mkdir()
    event('fitting',skill=skill)
    start,grads=ls.shared(m,rt,rows,out)
    old=read(CONTROL/skill/'initial.json')
    new=read(out/'initial.json')
    need(all(old[p]==new[p] for p in ('inputs','initial','sha')),'fitting source')
    for k in gs.SITES:
        first=new['energy'][str(k)]['singular']
        ref=old['energy'][str(k)]['singular']
        need(len(first)==len(ref)==4 and all(math.isclose(a,b,rel_tol=1e-5) for a,b in zip(first,ref)),'initial SVD')
    for arm in ARMS:
        try:train(m,rt,rows,skill,arm,start,grads,out,model)
        except OverflowError as ex:
            stable(m,rt)
            ps.record(out/(arm+'-failed.json'),dict(arm=arm,error=str(ex)))
            event('rejected',arm=arm,skill=skill)
        gc.collect()
    if not (out/'sibling-failed.json').exists():
        for label,mode in ls.DROP.items():
            ls.write(out,label,gs.ablate((out/'sibling.bin').read_bytes(),mode))
    stable(m,rt)


def train(m,rt,rows,skill,arm,start,grads,out,api):
    api.guard(32)
    stable(m,rt)
    begin=NOW()
    event('start-arm',skill=skill,arm=arm)
    local=arm in APPLIED
    if local:
        student=group_fit.Learner(start,*ls.MODES[arm])
        student.start(m,grads)
    else:
        need(arm in ('fwht','q2'),'control')
        student=compact.Compact(start,arm=='fwht')
    history=[]
    obj=cost.objective(m)
    for epoch in (1,2,3):
        for batch in cost.order(rows,epoch,2):
            api.guard(32)
            tick=NOW()
            j=len(history)
            trie,labels,n=cost.trace(batch)
            params=(trie,lambda h:obj(h,labels),j)
            entry=student.update(m,rt,*params) if local else student.update(m,*params)
            stable(m,rt)
            entry.update(ids=[r['case'] for r in batch],n=n,epoch=epoch,step=j,nodes=len(trie.ids),s=NOW()-tick)
            history.append(entry)
            event('update',arm=arm,skill=skill,**entry)
    need(len(history)==24,'exposures')
    elapsed=NOW()-begin
    blob=student.packet()
    need(len(blob)==4092,'budget')
    packet=ls.write(out,arm,blob)
    frozen=(out/(arm+'.bin')).read_bytes()
    if local:
        checks=student.compare(rt)
        checks['start']=student.start_check
        changed=rt.move([frozen])
        try:score=cost.fit_results(m,rows)
        finally:rt.move([])
        need(checks['entry']['states']==changed['states'],'wrong image')
    else:
        hooks=ls.unpack(arm,frozen)
        checks=student.compare()
        for k,z in student.current().items():
            need(all(t.equal(a.view(t.int32),b.view(t.int32)) for a,b in zip(z,hooks[0][k],strict=True)),'unpack')
        score=cost.fit_results(m,rows,hooks)
        checks['live_bytes']=sum(z.nbytes for pair in hooks[0].values() for z in pair)
    stable(m,rt)
    report=dict(steps=history,work=elapsed,packet=packet,checks=checks,fit=score,total_s=NOW()-begin)
    ps.record(out/(arm+'-fit.json'),report)
    event('fit',arm=arm,skill=skill,hits=score['hits'],n=score['n'],loss=score['loss'],s=report['total_s'])


def emit(serve,requests,hooks,label):
    tic=NOW()
    raw={}
    batches=[]
    for j in range(0,len(requests),8):
        keys=dict(list(requests.items())[j:j+8])
        ids,work=serve.generate(keys,hooks,LIMIT)
        need(not set(raw)&set(ids),'overlap')
        raw.update(ids)
        batches.append(work)
    need(set(raw)==set(requests),'records')
    doc=dict(arm=label,outputs=pin(raw),seconds=NOW()-tic,batches=batches)
    ps.record(OUT/(label+'.private'),raw)
    ps.record(OUT/(label+'.json'),doc)
    event('generated',arm=label,n=sum(r['emitted'] for r in batches),s=doc['seconds'],sha=doc['outputs'])
    return doc['outputs']


def sequence(enrolled,arm):
    """Tuples specify desired state, receipt suffix and the exact prompts to replay."""
    need(enrolled in ('A','B','AB'),'gate')
    for key in enrolled:
        yield key,key,(key,'AB') if enrolled=='AB' and arm in ARMS else (key,)
        yield '','clear-'+key,()
    if enrolled=='AB' and arm in ARMS:
        yield 'AB','AB',('AB',)
        if arm=='sibling':
            yield 'B','peel',('B','AB')
            yield '','clear-peel',()
        else:yield '','clear-AB',()
        yield 'BA','BA',('AB',)
        yield '','clear-BA',()


def serve_one(serve,rt,requests,touched,enrolled,arm):
    local=arm in APPLIED
    requested=''.join(k for k in enrolled if not
                (OUT/k/(('sibling' if arm in REMOVALS else arm)+'-failed.json')).exists())
    if not requested:return
    menu={k:(OUT/k/(arm+'.bin')).read_bytes() for k in requested}
    need(all(len(x)==4092 for x in menu.values()),'length')
    stable(serve.m,rt)
    log=[]
    replay=None
    hooks=()
    for state,tag,groups in sequence(requested,arm):
        begin=NOW()
        active=tuple(menu[k] for k in state)
        mutate=None
        if local:mutate=rt.move(active)
        else:hooks=tuple(ls.unpack(arm,q)[0] for q in active)
        elapsed=NOW()-begin
        event('transition',arm=arm,tag=tag,s=elapsed,live=rt.sha)
        rec=dict(state=state,tag=tag,elapsed=elapsed,frames=mutate,sha=rt.sha,
                 packet=len(active)*4092,decoded=sum(v.nbytes for h in hooks for pair in h.values() for v in pair))
        if state:
            rec['facts']=serve.facts(touched,hooks)
            rec['parity']=serve.parity(touched,hooks)
            rec['outputs']={q:emit(serve,requests[q]['base'],hooks,q+'-'+arm+'-'+tag) for q in groups}
            serve.release()
            if state=='B':
                # Compare direct B with B after removing A while retaining B.
                current=(rec['sha'],rec['facts']['raw_sha'],rec['outputs'])
                if tag=='peel':
                    need(replay==current,'different B after removal')
                else:replay=current
        else:stable(serve.m,rt)
        log.append(rec)
        ps.record(OUT/('state-'+arm+'-'+tag+'.json'),rec)
    stable(serve.m,rt)
    ps.record(OUT/(arm+'-trace.json'),log)


def run():
    from run import root,model,initialize,tokenizer
    need(sys.argv[1:]==['--fit'] and t.get_num_threads()==6,'explicit')
    admission=read('policies-verdict.json')
    allowed=''.join(k for k in 'AB' if admission['enroll'][k]['qualified'])
    need(allowed and digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==gs.PIN.hex(),'gate/model')
    del admission
    _,rows,requests,static=inputs(tokenizer)
    need(static==read('policies.json'),'prompts')
    old=read(CONTROL/'opening.json')
    probes=measure.keep(tokenizer)
    t.set_grad_enabled(False)
    begin=NOW()
    m=initialize()
    rt=ls.setup(m,model,os.environ['LIFT'])
    serve=PolicyStream(m,model,rt)
    ready=NOW()
    whole=ls.stamp(m)
    need(whole==old['full'] and rt.root==old['root']==SITE,'same model')
    ref=serve.facts(probes)
    need(ref['sha']==old['facts']['sha'] and ref['raw_sha']==old['facts']['raw_sha'],'facts')
    ps.record(OUT/'opening.json',dict(full=whole,root=rt.root,facts=ref,eligible=allowed,
                  load=ready-begin,setup=NOW()-begin,parity=serve.parity(probes),torch=t.__version__))
    serve.release()
    event('open',eligible=allowed,seconds=NOW()-begin)
    for key in allowed:
        fit(m,rt,key,rows[key])
        gc.collect()
    event('training-complete',seconds=NOW()-begin)
    # No development call precedes this point.
    for arm in (*ARMS,*REMOVALS):serve_one(serve,rt,requests,probes,allowed,arm)
    stable(m,rt)
    first=serve.facts(probes)
    final=ls.stamp(m)
    need(whole==final and ref['sha']==first['sha'] and ref['raw_sha']==first['raw_sha']
         and gs.anchors(rt.matrices)==SITE,'whole checkpoint')
    ps.record(OUT/'closing.json',dict(root=rt.root,whole=final,facts=first,peak=ps.peak(),elapsed_s=NOW()-begin))
    event('closed',elapsed=NOW()-begin,sha=final)


if __name__=='__main__':run()
