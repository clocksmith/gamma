"""Train diagonal Walsh coefficients through real integer weights. No LoRA input."""
import math,json,time
from pathlib import Path
import torch as t
import lattice as L
from lattice import SITES,WEIGHT,need
from train import forward,backward,clear,solver,cache,save_rows

def measure(state,payload):
    """Summarize the realized change to a clean base, using row chunks only."""
    need(not state.active,'clean base required')
    out={}
    for s,field in L.decode(payload).items():
        changed,old2,new2,code2=0,0.,0.,0.
        for lo,hi in L.sections():
            d=field.section(lo,hi).double()
            scale=state.scale[s][lo:hi]
            q=state.q[s][lo:hi]
            changed+=int(t.count_nonzero(d))
            old2+=float((q.double()*scale).square().sum())
            new2+=float((d*scale).square().sum())
            code2+=float(d.square().sum())
        out[s]=dict(changed=changed,relative=math.sqrt(new2/old2),
                    code_rms=math.sqrt(code2/(L.H*L.W)))
    return out
def rms(q):
    return math.sqrt(sum(float(q[a:b].double().square().sum()) for a,b in L.sections())/q.numel())
def evaluate(m,blocks,prefixes=None,params=None):
    if prefixes is None:prefixes=[None]*len(blocks)
    with t.no_grad():
        ms=[v for (_,p),pre in zip(blocks,prefixes,strict=True) for v in forward(m,p,params,pre).tolist()]
    clear(m)
    need(all(map(math.isfinite,ms)),'nonfinite margin')
    return ms
def step_time():
    return time.monotonic()
def time_change(state,remove=None,add=None):
    before=step_time()
    state.change(remove,add)
    changed=step_time()
    codes=state.roots()
    hashed=step_time()
    compute=[]
    for s in SITES:
        layer=state.m.layers[s][WEIGHT]
        if hasattr(state.m,'d'):
            need(state.m.d[f'model.layers.{s}.'+WEIGHT] is layer,'stale alias')
        for lo,hi in L.sections():
            need(t.equal(layer[lo:hi],state.q[s][lo:hi]*state.scale[s][lo:hi]),'bad view')
        compute.append(L.sha(layer))
    return dict(codes=codes,compute=compute,apply_s=changed-before,
                code_hash_s=hashed-changed,view_check_s=step_time()-hashed,seconds=step_time()-before)
def clean(state,start):
    need(state.roots()==L.Q16 and not state.active,'rollback')
    need(tuple(L.sha(state.m.layers[s][WEIGHT]) for s in SITES)==start,'compute rollback')
def fit(state,fit,group,size,out,emit):
    # Cache only immutable prefix state and use the same 25 derivative calls as plain LoRA.
    start=step_time()
    need(not state.active and state.roots()==L.Q16,'wrong starting state')
    m=state.m
    k=L.coefficients(size)
    rows=[r for rs,_ in fit for r in rs]
    need(len(rows)==48,'expected 48 fit cases')
    key=tuple(L.sha(m.layers[s][WEIGHT]) for s in SITES)
    rms0={s:rms(state.q[s]) for s in SITES}
    values={s:t.zeros(k,dtype=t.float64,requires_grad=True) for s in SITES}
    eta={s:.01*rms0[s]/math.sqrt(k) for s in SITES}
    opt=t.optim.Adam([dict(params=[values[s]],lr=eta[s]) for s in SITES],foreach=False)
    emit('trainer',group=group,size=size,code_rms=rms0,eta=eta,base_view=key)
    arm='walsh'+str(size)
    prefixes=[]
    old=None
    first=None
    for step in range(25):
        tick=step_time()
        opt.zero_grad(set_to_none=True)
        margins=[]
        grad={}
        with t.enable_grad():
            for s in SITES:
                w=m.layers[s][WEIGHT]
                need(w.is_leaf and w.grad is None and not w.requires_grad,'uncleared gradient')
                w.requires_grad_(True)
            for j,(rs,p) in enumerate(fit):
                if not step:
                    m0=backward(m,rs,p,capture=True)
                    prefixes.append(m._capture)
                else:m0=backward(m,rs,p,prefix=prefixes[j])
                margins.extend(m0.tolist())
                clear(m)
        if not step:
            first=margins
            emit('initial',margins=margins,cache_bytes=sum(map(cache.storage_bytes,prefixes)))
        back_s=step_time()-tick
        for s in SITES:
            w=m.layers[s][WEIGHT]
            w.requires_grad_(False)
            grad[s]=L.pullback(s,w.grad,state.scale[s],k)
            w.grad=None
            need(t.isfinite(grad[s]).all(),'nonfinite gradient')
            values[s].grad=grad[s]
        mult=(1+math.cos(math.pi*step/25))/2
        for g,s in zip(opt.param_groups,SITES,strict=True):g['lr']=eta[s]*mult
        opt.step()
        with t.no_grad():
            for s,v in values.items():
                n=float(v.norm())
                if n>.1*rms0[s]:v.mul_(.1*rms0[s]/n)
        before=step_time()
        payload=L.walsh_packet(values,size)
        state.change(old,payload)
        update_s=step_time()-before
        old=payload
        emit('update',arm=arm,step=step,lr_ratio=mult,grad_norm=[float(v.norm()) for v in grad.values()],
             value_norm=[float(v.detach().norm()) for v in values.values()],
             scores=margins,seconds=step_time()-tick,backward_s=back_s,encode_commit_s=update_s,
             parameter_bytes=k*16,optimizer_bytes=sum(x.numel()*x.element_size() for d in opt.state.values()
             for x in d.values() if isinstance(x,t.Tensor)),packet=L.sha(payload),**solver.summarize(rows,margins))
    packet_path=out/(arm+'.bin')
    with packet_path.open('xb') as f:f.write(old)
    packet=packet_path.read_bytes()
    require_end=L.sha(packet)
    need(require_end==L.sha(old),'packet changed on disk')
    prepare_s=step_time()-start
    ms=evaluate(m,fit,prefixes)
    verify_s=step_time()-start-prepare_s
    hashes=state.roots()
    with (out/'post.jsonl').open('x') as f:save_rows(f,rows,ms,group,arm)
    undo=time_change(state,remove=packet)
    clean(state,key)
    emit('fit',arm=arm,seconds=step_time()-start,prepare_s=prepare_s,final_s=verify_s,
         roots=hashes,undo=undo,sha=require_end,bytes=len(packet),**solver.summarize(rows,ms))
    return packet,hashes,first
