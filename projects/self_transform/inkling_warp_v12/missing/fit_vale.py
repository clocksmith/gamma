"""Vale. All fits use only B-FIT. No held-out generation is invoked here."""
from __future__ import annotations
import sys,os,gc,json,math
from pathlib import Path
import torch as t
import backprop as bp
import group_ops as gs
import measure,compact,factor12
import learn_seq as ls
import peft_session as ps
import target_loss as cost
import vale_fit as vf
import vale_packet as op
import vale_move as vm
from decision_loss import Branches
from audit_decisions import meters
from learn_seq import stable,NOW,event
from run_decisions import per_token,read
from run_policy import PolicyStream,SITE
from policy_data import TK,digest,inputs
from read_cases import pin,need

OUT=Path('missing-run')
B2=Path('decisions-run')
FITS=('rank4','q2','fwht',*op.ARMS)


def setup(m,api):
    path=os.environ['LIFT']
    rt=op.Runtime(bp.bind(m,api,path).matrices,path)
    stable(m,rt)
    need(rt.root==SITE,'source')
    return rt


def adapter(arm,student,raw):
    hooks=ls.unpack(arm,raw)
    check={} if arm=='rank4' else student.compare()
    for k,z in student.current().items():
        need(all(t.equal(a.view(t.int32),b.view(t.int32)) for a,b in zip(z,hooks[0][k],strict=True)),'unpack')
    check['live_bytes']=sum(z.nbytes for pair in hooks[0].values() for z in pair)
    return hooks,check


def train(api,m,rt,arm,method,rows,code,seed,gradient,reference):
    api.guard(32)
    stable(m,rt)
    begin=NOW()
    event('start-arm',arm=arm)
    local=arm in op.ARMS
    if local:
        student=vf.Learner(seed,arm)
        student.start(m,gradient)
    elif arm=='rank4':
        student=bp.LowRank(seed,4,False)
    else:
        need(arm in ('q2','fwht'),'control')
        student=compact.Compact(seed,arm=='fwht')
    steps=[]
    ordinary=cost.objective(m)
    for epoch in (1,2,3):
        for batch in cost.order(rows,epoch,2):
            api.guard(32)
            tick=NOW()
            index=len(steps)
            tree,y,n=cost.trace(batch)
            detail={}
            objective=vf.objective(method,m,code,batch,ordinary,y,detail)
            result=student.update(m,rt,tree,objective,index) if local else student.update(m,tree,objective,index)
            stable(m,rt)
            result.update(ids=[r['case'] for r in batch],n=n,nodes=len(tree.ids),epoch=epoch,
                          step=index,s=NOW()-tick,terms=detail)
            need(all(result[p]==reference[index][p] for p in ('ids','n','nodes','step','epoch')),'scope')
            steps.append(result)
            event('update',arm=arm,**result)
    need(len(steps)==24,'steps')
    raw=factor12.pack(student) if arm=='rank4' else student.packet()
    packet=ls.write(OUT,arm,raw)
    need(packet['bytes']==(258096 if arm=='rank4' else op.SIZE),'packet size')
    work=NOW()-begin
    event('frozen',arm=arm,work=work,**packet)
    movement={}
    if local:
        checks=student.compare(rt)
        checks['start']=student.start_check
        for k,spec in student.spec.items():
            item=vm.energy(m.attention.layers[k],spec,student.param[k].detach())
            need((item['sha'],item['skipped'])==checks['expected'][k],'image')
            movement[k]=item
        turn=rt.move([raw])
        try:
            need(turn['states']==checks['entry']['states'],'replay')
            result=per_token(m,rows,(),code)
        finally:rt.move([])
    else:
        hooks,checks=adapter(arm,student,raw)
        result=per_token(m,rows,hooks,code)
    stable(m,rt)
    report=dict(steps=steps,arm=arm,objective=method,work=work,checks=checks,packet=packet,measured=result,
                total_s=NOW()-begin,movement=movement,reuse=False)
    summary=meters(result)
    ps.record(OUT/(arm+'-fit.json'),report)
    event('fit',arm=arm,**summary)
    return movement


def reuse(previous):
    # Count the actual B2 time, including its own common seed, only once.
    raw=(B2/'rank4.bin').read_bytes()
    packet=ls.write(OUT,'rank4',raw)
    need(packet==previous['packet'],'B2 reuse')
    xs=ls.unpack('rank4',raw)[0]
    live=sum(z.nbytes for pair in xs.values() for z in pair)
    result=read(B2/'revised.json')
    report=dict(steps=previous['steps'],arm='rank4',objective='B2',work=previous['s']-previous['initial'],
                checks=dict(live_bytes=live),packet=packet,measured=result,total_s=previous['s']+result['time_s'],
                movement={},reuse=True)
    ps.record(OUT/'rank4-fit.json',report)
    event('reuse',arm='rank4',**packet,**meters(result))


def controls(rt,layers,target):
    need(not rt.active,'original weights')
    begin=NOW()
    matched,details=vm.match(layers,(OUT/'shift.bin').read_bytes(),target)
    full=(OUT/'both.bin').read_bytes()
    packets={name:op.remove(full,name) for name in op.DROPS}
    packets['matched']=matched
    report={}
    for name,raw in packets.items():
        packet=ls.write(OUT,name,raw)
        entry=rt.move([raw])
        leave=rt.move([])
        report[name]=dict(packet=packet,entry=entry,leave=leave)
    ps.record(OUT/'controls.json',dict(controls=report,movement=details,seconds=NOW()-begin))
    event('controls',matched=[v['matched'] for v in details.values()])


def main():
    from run import root,model,initialize,tokenizer
    need(sys.argv[1:]==['--train'] and t.get_num_threads()==6,'invocation')
    need(TK==digest((root/'tokenizer.json').read_bytes()) and gs.PIN.hex()==digest((root/'manifest.json').read_bytes()),'source')
    need(not Path('query.json').exists() and not any((base/file).exists() for base in (Path('missing'),OUT)
                 for file in ('query.json','manifest.json','create_cases.py')),'evaluation outside fitting')
    _,train,_,binding=inputs(tokenizer)
    rows=train['B']
    need(binding==read('policies.json') and len(rows)==16 and all(r['case'].startswith('B-FIT-') for r in rows),'cases')
    code=Branches(rows)
    need(code.null()==read('trie.json')['B'],'objective')
    ref=read(B2/'opening.json')
    previous=read(B2/'fit.json')
    method='B2' if read('decision-verdict.json')['admitted'] else 'weighted'
    t.set_grad_enabled(False)
    begin=NOW()
    m=initialize()
    rt=setup(m,model)
    serve=PolicyStream(m,model,rt)
    keep=measure.keep(tokenizer)
    whole=ls.stamp(m)
    first=serve.facts(keep)
    need(whole==ref['full'] and first['raw_sha']==ref['facts']['raw_sha'],'original probes')
    ps.record(OUT/'opening.json',dict(root=rt.root,full=whole,facts=first,parity=serve.parity(keep),
                                     seconds=NOW()-begin,method=method,exposures=64))
    serve.release()
    event('opened',method=method,root=rt.root,seconds=NOW()-begin)
    seed,gradient=ls.shared(m,rt,rows,OUT)
    initial=read(OUT/'initial.json')
    prior=read(B2/'initial.json')
    need(all(initial[k]==prior[k] for k in ('sha','inputs','initial')),'initial score')
    need(all(math.isclose(x,y,rel_tol=1e-5) for k in ('11','17','23') for x,y in
             zip(initial['energy'][k]['singular'],prior['energy'][k]['singular'],strict=True)),'initial SVD')
    target=None
    for arm in FITS:
        if arm=='rank4' and method=='B2':
            reuse(previous)
            continue
        try:
            result=train(model,m,rt,arm,method,rows,code,seed,gradient,previous['steps'])
            if arm=='both':target=result
        except OverflowError as error:
            stable(m,rt)
            ps.record(OUT/(arm+'-failed.json'),dict(arm=arm,error=str(error)))
            event('disqualified',arm=arm)
        gc.collect()
    if target is not None and (OUT/'shift-fit.json').is_file():controls(rt,m.attention.layers,target)
    stable(m,rt)
    final=serve.facts(keep)
    verify=ls.stamp(m)
    need(whole==verify and final['raw_sha']==first['raw_sha'] and gs.anchors(rt.matrices)==rt.root,'final')
    ps.record(OUT/'closing.json',dict(whole=verify,root=rt.root,facts=final,elapsed_s=NOW()-begin,peak=ps.peak()))
    event('closed',root=rt.root,seconds=NOW()-begin)


if __name__=='__main__':main()
