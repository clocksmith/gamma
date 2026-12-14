"""Second attempt on the same known descriptions. Never changes the original judgment."""
from __future__ import annotations
import json,os,sys,math,gc
from pathlib import Path
import torch as t
import backprop as bp
import group_ops as gs
import learn_seq as ls
import peft_session as ps
import target_loss as cost
import measure,factor12
from learn_seq import NOW,stable,event
from run_policy import PolicyStream,SITE
from policy_data import TK,digest,inputs,LIMIT
from read_cases import need,pin
from decision_loss import Branches,summary

OUT=Path('decisions-run')
FIRST=Path('policies-run')


def read(p):return json.loads(Path(p).read_bytes())


def fit(m,rt,rows,code):
    from run import model
    begin=NOW()
    seed,gradient=ls.shared(m,rt,rows,OUT)
    del gradient
    note=read(OUT/'initial.json')
    ref=read(FIRST/'B/initial.json')
    need(all(note[k]==ref[k] for k in ('sha','inputs','initial')),'same fit')
    need(all(math.isclose(a,b,rel_tol=1e-5) for k in ('11','17','23') for a,b in
        zip(note['energy'][k]['singular'],ref['energy'][k]['singular'],strict=True)),'start')
    fresh=bp.LowRank(seed,4,False)
    old=read(FIRST/'B/rank4-fit.json')['steps']
    obj=cost.objective(m)
    steps=[]
    for epoch in (1,2,3):
        for batch in cost.order(rows,epoch,2):
            model.guard(32)
            tick=NOW()
            tree,y,n=cost.trace(batch)
            index=len(steps)
            detail={}
            criterion=code.criterion(m,batch,obj,y,detail)
            result=fresh.update(m,tree,criterion,index)
            stable(m,rt)
            result.update(ids=[r['case'] for r in batch],n=n,nodes=len(tree.ids),epoch=epoch,
                step=index,s=NOW()-tick,terms=detail)
            need(all(result[k]==old[index][k] for k in ('ids','n','nodes','epoch','step','lr')),'scope')
            steps.append(result)
            event('update',**result)
    need(len(steps)==24,'length')
    packet=ls.write(OUT,'rank4',factor12.pack(fresh))
    new=factor12.unpack((OUT/'rank4.bin').read_bytes())
    for k,z in fresh.current().items():
        need(all(t.equal(a.view(t.int32),b.view(t.int32)) for a,b in zip(z,new[k],strict=True)),'decode')
    fit=dict(steps=steps,packet=packet,s=NOW()-begin,initial=note['seconds'])
    ps.record(OUT/'fit.json',fit)
    event('frozen',seconds=fit['s'],sha=packet['sha'])


@t.no_grad()
def per_token(m,rows,hooks,code):
    from run import model
    logs={}
    begin=NOW()
    for group in cost.order(rows,0,2):
        model.guard(32)
        tree,y,n=cost.trace(group)
        h=bp.features(m,tree,hooks)
        z=m.logits(h)
        need(z.shape==(n,200058) and bool(t.isfinite(z).all()),'logits')
        nll=t.nn.functional.cross_entropy(z,y,reduction='none')
        got=z.argmax(1)==y
        offset=0
        for row in group:
            name=row['case']
            end=offset+len(row['goal'])
            split={}
            for j in code.paths[name]:
                child=code.split[tuple(row['goal'][:j])]
                zz=z[offset+j,list(child)].tolist()
                split[str(j)]=dict(index=child.index(row['goal'][j]),logits=zz)
            logs[name]=dict(n=end-offset,nll=nll[offset:end].tolist(),right=got[offset:end].tolist(),branch=split)
            offset=end
        need(offset==n,'partition')
        del z,h,tree
    return dict(events=logs,outcome=summary(logs),time_s=NOW()-begin,order=code.pair_stats(logs))


def generate(serve,requests,hooks,tag):
    begin=NOW()
    generated={}
    batches=[]
    for j in range(0,len(requests),8):
        selected=dict(list(requests.items())[j:j+8])
        raw,stats=serve.generate(selected,hooks,LIMIT)
        need(not set(generated)&set(raw),'unique')
        generated.update(raw)
        batches.append(stats)
    need(set(generated)==set(requests),'complete')
    elapsed=NOW()-begin
    ps.record(OUT/(tag+'.private'),generated)
    ps.record(OUT/(tag+'.json'),dict(arm=tag,seconds=elapsed,batches=batches,outputs=pin(generated)))
    event('generated',arm=tag,s=elapsed,outputs=pin(generated))


def run():
    from run import root,model,initialize,tokenizer
    need(sys.argv[1:]==['--train'] and t.get_num_threads()==6,'invocation')
    need(TK==digest((root/'tokenizer.json').read_bytes()) and gs.PIN.hex()==digest((root/'manifest.json').read_bytes()),'source')
    _,train,requests,binding=inputs(tokenizer)
    need(binding==read('policies.json'),'cases')
    code=Branches(train['B'])
    null={key:Branches(rows).null() for key,rows in train.items()}
    need(null==read('trie.json'),'objective')
    reference=read(FIRST/'opening.json')
    expected=read('policies-verdict.json')
    need(not expected['enroll']['B']['qualified'] and len(expected['scores']['B-lora']['correct'])==3,'previous failure')
    del expected
    t.set_grad_enabled(False)
    start=NOW()
    m=initialize()
    rt=ls.setup(m,model,os.environ['LIFT'])
    serve=PolicyStream(m,model,rt)
    keep=measure.keep(tokenizer)
    whole=ls.stamp(m)
    first=serve.facts(keep)
    need(whole==reference['full'] and first['raw_sha']==reference['facts']['raw_sha'] and rt.root==SITE,'same model')
    ps.record(OUT/'opening.json',dict(root=rt.root,full=whole,facts=first,parity=serve.parity(keep),seconds=NOW()-start))
    serve.release()
    event('opened',root=rt.root,seconds=NOW()-start)
    fit(m,rt,train['B'],code)
    stable(m,rt)
    for k,path in (('previous',FIRST/'B/rank4.bin'),('revised',OUT/'rank4.bin')):
        teacher=[factor12.unpack(path.read_bytes())]
        rec=per_token(m,train['B'],teacher,code)
        if k=='previous':
            old=read(FIRST/'B/rank4-fit.json')['fit']
            need(old['hits']==rec['outcome']['hits'] and abs(old['loss']-rec['outcome']['nll'])<1e-4,'replay')
        ps.record(OUT/(k+'.json'),rec)
        event('breakdown',arm=k,outcome=rec['outcome'],order=rec['order'],s=rec['time_s'])
    del teacher
    gc.collect()
    for state in ('B','AB','BA'):
        tick=NOW()
        hooks=[factor12.unpack((FIRST/'A/rank4.bin' if k=='A' else OUT/'rank4.bin').read_bytes()) for k in state]
        load=NOW()-tick
        check=serve.facts(keep,hooks)
        ps.record(OUT/('adapter-'+state+'.json'),dict(arm=state,load=load,facts=check,parity=serve.parity(keep,hooks),
            bytes=sum(x.nbytes for h in hooks for pair in h.values() for x in pair)))
        if state=='B':generate(serve,requests['B']['base'],hooks,'B-revised')
        generate(serve,requests['AB']['base'],hooks,'AB-revised-'+state)
        serve.release()
        stable(m,rt)
        del hooks
    final=serve.facts(keep)
    verify=ls.stamp(m)
    need(whole==verify and final['raw_sha']==first['raw_sha'] and gs.anchors(rt.matrices)==rt.root,'parity')
    ps.record(OUT/'closing.json',dict(whole=verify,root=rt.root,facts=final,elapsed_s=NOW()-start,peak=ps.peak()))
    event('closed',seconds=NOW()-start,root=rt.root)


if __name__=='__main__':run()
