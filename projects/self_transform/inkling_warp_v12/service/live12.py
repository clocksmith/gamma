"""One model, one numerical graph and fixed inputs shared by the two fit stages."""
from __future__ import annotations
import json, time, os, sys
from pathlib import Path
from time import perf_counter as clock
import torch as t
import torch.nn.functional as F
import peft_session as ps
import program12 as cl
import backprop as bp
import protocol12 as plan
from source12 import TASKS,CODES,TOKENIZER,form,subset,pin,digest,need
from measure import keep


def load(file):
    return json.loads(Path(file).read_bytes())


def record(path,value):
    ps.record(Path(path),value)


def message(event,**detail):
    print(json.dumps(dict(event=event,time=time.strftime('%FT%TZ',time.gmtime()),
                peak_kib=ps.peak())|detail,allow_nan=False),flush=True)


def batch_paths(seq):
    from run import Paths,model
    model.guard(32)
    return Paths(seq)


def sample_batches(rows,epoch):
    return [(batch_paths([list(r.ids) for r in batch]),batch,len(batch)) for batch in plan.groups(rows,epoch)]


def inspect(tok,root):
    need(digest((root/'tokenizer.json').read_bytes())==TOKENIZER,'tokenizer')
    need(digest((root/'manifest.json').read_bytes())==cl.PIN.hex(),'base')
    need(not Path('bank/test.csv').exists(),'no official assessment')
    contract=load('manifest12.json')
    data={k:subset(contract,'bank',tok,k) for k in (*TASKS,'dev')}
    ctx,info=plan.contexts(data,tok)
    need(len({q.idx for qs in data.values() for q in qs})==192,'overlap')
    for task in TASKS:
        for epoch in range(4):
            batches=plan.groups(data[task],epoch)
            need(set(data[task])=={q for b in batches for q in b},'fitting coverage')
    for text in ctx.values():
        for q in data['dev']:form(tok,q.text,text)
    return data,ctx,info


def train_loss(lm,task):
    head=lm.d['lm_head.weight'][list(CODES)].float()
    axis=2 if task=='channel' else 1
    def objective(h,rows):
        z=30*t.tanh((h@head.T)/30)
        targets=t.tensor([q.y for q in rows])
        odds=z.view(-1,2,2).logsumexp(axis)
        win=z.detach().argmax(1)
        hit=win//2 if axis==2 else win%2
        return F.cross_entropy(odds,targets),int((hit==targets).sum())
    return objective


def read_batch(lm,seqs,overlays=(),factual=False,plain=False):
    before=clock()
    p=batch_paths(seqs)
    begin=clock()
    if plain:
        lm.active=[]
        lm.dist=p.dist
        lm.conv=p.conv
        h=lm.hidden(p.ids)[p.ends]
    else:
        h=bp.features(lm,p,overlays)
    head=clock()
    z=lm.logits(h).contiguous()
    end=clock()
    need(z.shape==(len(seqs),200058) and bool(t.isfinite(z).all()),'vocabulary')
    letters=[146946,145914] if factual else list(CODES)
    sha=digest(memoryview(z.numpy()).cast('B'))
    values=dict(scores=z[:,letters].tolist(),winners=z.argmax(1).tolist())
    elapsed=dict(model_s=head-begin,head_s=end-head,paths_s=begin-before,
                 nodes=len(p.ids),context=p.total,num=len(p.ends),peak_kib=ps.peak(),sha=sha)
    return h,values,elapsed


def predict(m,rows,hooks=(),tokenizer=None,context='',factual=False,plain=False,width=8):
    seqs=([x[2] for x in rows] if factual else
          [form(tokenizer,r.text,context) if context else list(r.ids) for r in rows])
    out=dict(ids=[r[1] if factual else r.idx for r in rows],
             scores=[],winners=[],logs=[],digest=pin(seqs))
    chunks=[]
    for i in range(0,len(seqs),width):
        v,p,cost=read_batch(m,seqs[i:i+width],hooks,factual,plain)
        out['logs'].append(cost)
        for k,x in p.items():out[k].extend(x)
        chunks.append(v)
    out['sha']=pin([q['sha'] for q in out['logs']])
    return out,t.cat(chunks)


def initials(m,rows,task):
    tick=clock()
    message('initial-gradient',task=task)
    obj=train_loss(m,task)
    data=sample_batches(rows,0)
    info,adj,log=bp.gradient_start(m,data,obj)
    log.update(sha=pin([[r.idx for r in pack] for _,pack,_ in data]),total_s=clock()-tick)
    message('initial-complete',task=task,loss=log['initial'],seconds=log['total_s'])
    return info,adj,log


def optimize(lm,rt,rows,task,name,learner,paired=False):
    """The two families receive the identical schedule including the initial gradient."""
    start=clock()
    obj=train_loss(lm,task)
    result=[]
    for epoch in (1,2,3):
        for tree,batch,count in sample_batches(rows,epoch):
            step=len(result)
            point=clock()
            args=(tree,lambda h:obj(h,batch),step)
            r=learner.update(lm,rt,*args) if paired else learner.update(lm,*args)
            need(not rt.active and rt.root==rt.sha,'base did not return')
            r.update(epoch=epoch,step=step,ids=[q.idx for q in batch],s=clock()-point,
                     nodes=len(tree.ids),tokens=tree.total,peak_kib=ps.peak())
            result.append(r)
            message('update',arm=name,task=task,step=step,correct=r['measure'],
                    loss=r['loss'],seconds=r['s'])
    need(len(result)==24,'budget')
    return dict(trace=result,elapsed=clock()-start)


def packet(out,name,raw):
    path=out/(name+'.bin')
    with path.open('xb') as f:f.write(raw)
    need(path.read_bytes()==raw,'packet')
    return dict(sha=digest(raw),size=len(raw))


class Session:
    def __init__(self,out,compare=None):
        from run import initialize,tokenizer,root,model
        t.set_grad_enabled(False)
        self.out=Path(out)
        self.tok=tokenizer
        self.data,self.ctx,info=inspect(tokenizer,root)
        self.keep=keep(tokenizer)
        self.start=clock()
        self.m=initialize()
        load_s=clock()-self.start
        before,_=predict(self.m,self.keep,factual=True,plain=True,width=16)
        self.rt=bp.bind(self.m,model,os.environ['LIFT'])
        self.baseline=self.facts()
        need(before['sha']==self.baseline['sha'],'graph installation')
        meta=dict(root=self.rt.root,probe=self.baseline,load_s=load_s,control=info,
                  verified_prefix=before['sha'],python=sys.version,torch=t.__version__,threads=t.get_num_threads(),
                  base=cl.PIN.hex(),attention_bytes=sum(x.nbytes for x in self.rt.matrices.values()))
        if compare is not None:
            start=load(Path(compare)/'start.json')
            need(meta['root']==start['root'] and start['probe']['sha']==before['sha'],'different startup')
            replay=self.read('dev')[0]
            need(replay['sha']==load(Path(compare)/'base.json')['dev']['sha'],'development baseline')
            meta['replay']=replay['sha']
        record(self.out/'start.json',meta)
        message('ready',load_s=load_s,sha=self.rt.sha,probe=before['sha'])

    def facts(self,hooks=()):
        return predict(self.m,self.keep,hooks,factual=True,width=16)[0]

    def read(self,name,hooks=(),context=''):
        return predict(self.m,self.data[name],hooks,self.tok,context)

    def test(self,name,hooks=(),task=None):
        t0=clock()
        info=dict(label=name,sha=self.rt.sha)
        if task:info['fit']=self.read(task,hooks)[0]
        info['dev']=self.read('dev',hooks)[0]
        info['retention']=self.facts(hooks)
        info['seconds']=clock()-t0
        record(self.out/(name+'.json'),info)
        message('evaluated',arm=name,seconds=info['seconds'])
        return info

    def finish(self):
        rt=self.rt
        need(not rt.active and cl.anchors(rt.matrices)==rt.root==rt.sha,'ending state')
        final=self.facts()
        need(self.baseline['sha']==final['sha'],'logits')
        result=dict(sha=rt.sha,elapsed_s=clock()-self.start,peak_kib=ps.peak(),logit_sha=final['sha'])
        record(self.out/'final.json',result)
        message('returned',**result)
