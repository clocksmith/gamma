"""Three Doppler live projections with 2^-30 residuals and no retained CPU copy."""
import sys,os,json,time,ctypes,weakref,gc
from pathlib import Path
import torch as t
from run import model,initialize,tokenizer
import deployed as old
from read_cases import pin,need
from functions_data import supports
import stream12,measure,backprop as bp,learn_seq as learn,peft_session as ps
import pipe_gqa as link
from program12 import anchors
from guard_device import registration,SITES

SWITCHES=('','A','AB','ABC','BC','C','','BC','')
OUT=Path('residue-device-run')
NOW=time.perf_counter


def elevate(m,client,packets,previous):
    tick=NOW()
    m.__class__=ps.install(model)
    m.active=[]
    slots={k:m.layers[k][bp.O].detach().numpy() for k in SITES}
    need(anchors(slots)==previous['root'],'original projection hash')
    holders=[]
    for k in SITES:
        q=m.layers[k][bp.O]
        need(q is m.d[f'model.layers.{k}.'+bp.O] and q.data_ptr()==slots[k].ctypes.data,'identity')
        need(q.dtype==t.float32 and q.is_contiguous() and not q.requires_grad and q._base is None,'storage')
        need(sum(v.untyped_storage().data_ptr()==q.untyped_storage().data_ptr() for v in m.d.values())==1,'alias')
        holders.extend(map(weakref.ref,(q,slots[k],slots[k].base)))
    del q
    reg=registration(slots,packets,SWITCHES)
    for state,h in reg['flat'].items():
        if state:need(h==previous['singles'][state]['install']['sha'],'pinned host identity')
    client.provision(slots,packets,reg)
    # Model entries are anonymous FP32 arrays belonging to this process only.
    for i in SITES:
        slots[i].fill(0)
        del m.layers[i][bp.O]
        del m.d[f'model.layers.{i}.'+bp.O]
    slots.clear()
    gc.collect()
    expired=sum(r() is None for r in holders)
    need(expired==9,'CPU copy retained')
    ctypes.CDLL(None).malloc_trim(0)
    m.attention=old.DeviceSites(m,client)
    return dict(digests=reg,expired=expired,seconds=NOW()-tick,backup=0,words=3*2304*3072)


def main():
    need(sys.argv[1:]==['--projection'] and t.get_num_threads()==6,'contract')
    need(not Path('bank/test.csv').exists(),'test data')
    t.set_grad_enabled(False)
    guard=Path(os.environ['CHECK_ROOT']).resolve()
    check=old.read(guard/'guard.json')
    need(check['accepted']==19 and check['correct_products']==27 and check['refused']==['X','DEJ','ED'],'synthetic gate')
    need(Path('precision-verdict.json').exists(),'CPU measurements absent')
    outcomes=[json.loads(l) for l in Path('precision/observed.jsonl').read_text().splitlines()]
    prior=outcomes[-1]
    need(prior['domain']==3,'reverse assignment')
    _,cases,meta=supports(tokenizer)
    need(meta==old.read('functions.json'),'identical requests')
    base=cases['base']
    control=measure.keep(tokenizer)
    packets={k:old.packet(name) for k,name in old.TAG.items()}
    begin=NOW()
    m=initialize()
    full=learn.stamp(m)
    outside=old.nontarget(m)
    need(full==old.read('precision-run/open.json')['model']==old.read('functions-run/closing.json')['whole'],'starting hash')
    learn.event('initial',full=full,seconds=NOW()-begin)
    directory=Path.cwd()
    try:
        os.chdir(guard)
        worker=link.Client()
    finally:os.chdir(directory)
    with worker as client:
        start=elevate(m,client,packets,prior)
        ps.record(OUT/'opening.json',dict(whole=full,other=outside,approval=check,setup=start))
        run=stream12.Run(m,model,None)
        history={}
        for j,name in enumerate(SWITCHES):
            move=client.move(name) if j else None
            observed=old.score(run,client,base,control,())
            pair=observed['complete'],observed['facts']['raw_sha']
            need(history.setdefault(name,pair)==pair,'repeated logits')
            ps.record(OUT/f'step-{j}.json',dict(state=name,move=move,**observed))
            learn.event('step',j=j,state=name,seconds=observed['seconds'])
            if name=='A':
                offset=len(client.calls)
                tokens,work=run.generate(base,())
                need(work['first_logits']==pair[0],'cache start')
                calls=client.calls[offset:]
                need(len(calls)==7*(1+len(work['elapsed'])),'all token calls')
                ps.record(OUT/'A.private',tokens)
                ps.record(OUT/'A.json',dict(work=work,calls=len(calls),rows=sum(a[1] for a in calls),
                            projection_s=sum(a[3] for a in calls)))
                run.release()
                learn.event('emitted',n=work['emitted'],seconds=work['seconds'])
        receipt=client.finish()
    rest=old.nontarget(m)
    need(rest==outside and receipt['end']['closing']==prior['root'],'return')
    ps.record(OUT/'closing.json',dict(remaining=rest,transfers=receipt,peak_kib=ps.peak(),elapsed=NOW()-begin))
    learn.event('finished',elapsed=NOW()-begin,bytes=receipt['bound']['returnBytes'])


if __name__=='__main__':main()
