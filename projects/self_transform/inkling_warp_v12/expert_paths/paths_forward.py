"""Change only discrete expert selection in a recomputed 48-step forward."""
from pathlib import Path
import sys,os,textwrap,hashlib,json,time,zlib
import numpy as np
import torch as t
import stream12,learn_seq as learn,peft_session as ps
import precision_math as pm
from run_precision import read,FIT,menu,supports,PIN,TK,digest,anchors,need
from run import initialize,tokenizer,model,root,Paths

STEPS=[*range(6),*list(range(6,18))*3,*range(18,24)]
OUT=Path('paths-run')
INPUT=Path('precision-run')
now=time.perf_counter


def observer(api):
    raw=api.src
    fn=raw[raw.index('    def moe('):raw.index('    def block(')]
    marker='        prob = scores.gather(1, ids)'
    need(fn.count(marker)==1,'projection site')
    fn=textwrap.dedent(fn.replace(marker,'        ids = self.observe(scores,ids,w,i)\n'+marker))
    space={}
    exec(compile(fn,'pinned-router-observation','exec'),vars(api),space)
    return space['moe']


def choose(values,proposal,fixed,mode):
    # Lexicographic order: decreasing gate score, then increasing expert number.
    if mode=='native':return proposal
    if mode=='order':return fixed
    need(mode=='set','policy')
    first=fixed.sort(1).values
    permutation=values.gather(1,first).argsort(dim=1,descending=True,stable=True)
    return first.gather(1,permutation).contiguous()


class Gate:
    def __init__(self,n,reference=None,mode='native'):
        self.n=n
        self.ref=reference
        self.mode=mode
        self.kept=[]
        self.gap=[]
        self.proposed=[]

    def __call__(self,scores,ids,w,i):
        j=len(self.kept)
        need(i==STEPS[j] and ids.shape==(self.n,8) and scores.shape==(self.n,128),'schedule')
        rank=scores+w['mlp.gate.e_score_correction_bias']
        need(bool(t.isfinite(rank).all()),'gate scores')
        # Re-check the selected boundary with an independent max over rejected IDs.
        selected=rank.gather(1,ids)
        outside=rank.scatter(1,ids,-t.inf).amax(1)
        gap=selected[:,7]-outside
        need(bool((gap>=0).all()) and bool((selected.diff(dim=1)<=0).all()),'cut')
        kept=choose(rank,ids,None if self.ref is None else self.ref[j],self.mode)
        self.gap.append(gap)
        self.kept.append(kept)
        self.proposed.append(ids)
        return kept

    def close(self):
        need(len(self.kept)==48,'visits')
        return t.stack(self.kept),t.stack(self.gap),t.stack(self.proposed)


def instrument(serve):
    # No publication overlay, so only the native packed mixture is active.
    class Watch(serve.normal):
        moe=observer(model)
    serve.normal=Watch


def make_images(arrays,arm,packets):
    sites=pm.ex.spec(arm,packets)
    guide=read(INPUT/(arm+'-projection.json'))
    table={k:{} for k in ('target','s23','s16','reverse')}
    for i,raw in arrays.items():
        delta,_=pm.intended(raw,arm,sites[i])
        for method,group in table.items():
            val=pm.materialize(raw,delta,arm,sites[i],method)
            need(pm.sha(val)==guide[str(i)]['methods'][method]['digest'],'image')
            group[i]=t.from_numpy(val)
    return table


def score(z,reference=None,other=None):
    if reference is None:reference=z
    diff=z.double()-reference.double()
    out=dict(sha=pm.sha(z),top=z.argmax(1).tolist(),errors=[pm.stats(r) for r in diff])
    if other is not None:
        out.update(cross=[float(x@y) for x,y in zip(diff,other.double()-reference.double(),strict=True)],
                   residual=[pm.stats(r) for r in z.double()-other.double()])
    return out


def execute(serve,inputs,table,arm):
    elapsed=now()
    count=len(Paths(inputs).ids)
    records={}
    tags={}
    store=[]
    def forward(name,image,ref=None,mode='native',baseline=None,alternate=None):
        tick=now()
        gate=Gate(count,ref,mode)
        serve.m.observe=gate
        try:
            with pm.tap(serve.read,table[image]):
                z=serve.full(inputs)
        finally:del serve.m.observe
        kept,gaps,proposed=gate.close()
        changed=(kept.sort(dim=-1).values!=proposed.sort(dim=-1).values).any(-1)
        order=(kept!=proposed).any(-1)
        if mode=='native':
            need(not bool(order.any()),'native')
            expected=read(INPUT/(arm+'-results.json'))['panels'][image]['requests']
            need(pm.sha(z)==expected['sha'],'full score match '+name)
        else:
            need(t.equal(kept.sort(dim=-1).values,ref.sort(dim=-1).values),'membership')
            if mode=='order':need(t.equal(kept,ref),'exact order')
        rec=score(z,baseline,alternate)
        rec.update(seconds=now()-tick,image=image,mode=mode,overruled=changed.sum(1).tolist(),
                   reordered=(order&~changed).sum(1).tolist(),route=pm.sha(kept.byte()))
        records[name]=rec
        tags[name]=len(store)
        store.append(kept.byte().numpy())
        learn.event('path',arm=arm,trial=name,seconds=rec['seconds'],overrides=int(changed.sum()))
        return z,kept,gaps
    base,route,sep=forward('target','target')
    for name in ['s23','s16','reverse']:
        z,selected,ng=forward(name,name,baseline=base)
        where=(route.sort(dim=-1).values!=selected.sort(dim=-1).values).any(-1).nonzero()
        if len(where):
            j=int(where[0,0])
            ix=where[where[:,0]==j][:,1]
            records[name]['first']={'step':j,'nodes':ix.tolist(),'target_gap':sep[j,ix].tolist(),
                                     'changed_gap':ng[j,ix].tolist()}
        forward(name+'.sets',name,route,'set',base,z)
        forward(name+'.order',name,route,'order',base,z)
        forward(name+'.back','target',selected,'set',base,z)
    data=np.stack(store)
    # XOR against the target bytes so unchanged paths compress to zero.
    data[1:]^=data[0]
    packed=zlib.compress(data.tobytes(),9)
    with (OUT/(arm+'.routes')).open('xb') as f:f.write(packed)
    ps.record(OUT/(arm+'.json'),dict(sha=digest(packed),shape=list(data.shape),records=records,tags=tags,
              seconds=now()-elapsed,bytes=len(packed),route_workspace=data.nbytes,
              control_bytes=sum(x.numel()*x.element_size() for group in table.values() for x in group.values())))


def main():
    begin=now()
    need(sys.argv[1:]==['--paths'] and t.get_num_threads()==6 and not Path('bank/test.csv').exists(),'contract')
    need(digest((root/'manifest.json').read_bytes())==PIN.hex() and digest((root/'tokenizer.json').read_bytes())==TK,'checkpoint')
    _,cases,meta=supports(tokenizer)
    need(meta==read('functions.json'),'cases')
    rows=cases['base']
    names=sorted(rows,key=lambda k:(len(rows[k]),k))
    prompts=[rows[k] for k in names]
    p=Paths(prompts)
    trail=[(p.dist[n]>=0).nonzero().flatten().tolist() for n in p.ends]
    packets=menu(FIT,'images.json')
    ref=read(INPUT/'open.json')
    need(all(digest(packets[k])==ref['programs'][k]['sha'] for k in 'AQ'),'packets')
    t.set_grad_enabled(False)
    m=initialize()
    rt=learn.setup(m,model,os.environ['LIFT'])
    whole=learn.stamp(m)
    need(whole==ref['model'] and rt.root==ref['root'] and len(m.d)==822,'loaded')
    serve=stream12.Run(m,model,rt)
    instrument(serve)
    learn.event('ready',seconds=now()-begin,nodes=len(p.ids))
    for arm in 'AQ':
        execute(serve,prompts,make_images(rt.matrices,arm,packets),arm)
    final=learn.stamp(m)
    learn.stable(m,rt)
    need(whole==final and anchors(rt.matrices)==rt.root,'unchanged')
    ps.record(OUT/'record.json',dict(before=whole,after=final,root=rt.root,
                requests=names,trail=trail,schedule=STEPS,count=len(p.ids),lengths=list(map(len,prompts)),
                peak=ps.peak(),seconds=now()-begin,torch=t.__version__))
    learn.event('finish',seconds=now()-begin)

if __name__=='__main__':main()
