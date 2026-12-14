"""One checkpoint, two separately fitted controls, common prefix sharing and independent decoding."""
from __future__ import annotations
import sys,gc,json,os
from pathlib import Path
import torch as t
import target_loss as cost
import backprop as bp
import peft_session as ps
import measure,stream12,factor12,group_ops
import learn_seq as session
from learn_seq import NOW,event
from read_cases import need,pin
from policy_data import LIMIT,inputs,digest,TK

ROOT=Path('policies-run')
SITE='bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc'


def trie(seqs):
    """Use the same attention and convolution mask as run.Paths up to the 1024-token window."""
    from run import Paths
    if max(map(len,seqs))<=512:return Paths(seqs)
    need(max(map(len,seqs))+LIMIT<=1024,'context')
    p=Paths.__new__(Paths)
    vertices={}
    pred=[]
    ids=[]
    ends=[]
    for seq in seqs:
        pos=-1
        for token in seq:
            key=(pos,token)
            if key not in vertices:
                vertices[key]=len(pred)
                pred.append(pos)
                ids.append(token)
            pos=vertices[key]
        ends.append(pos)
    n=len(ids)
    need(0<n<=900,'node bound')
    p.ids,p.ends,p.total=ids,ends,sum(map(len,seqs))
    p.dist=t.full((n,n),-1,dtype=t.long)
    for j,parent in enumerate(pred):
        if parent!=-1:
            mask=p.dist[parent]>=0
            p.dist[j,mask]=p.dist[parent,mask]+1
        p.dist[j,j]=0
    p.prev=[]
    k=t.arange(n)
    parents=t.tensor(pred+[-1])
    for _ in range(4):
        p.prev.append((k.clamp(min=0),(k>=0).float()[:,None]))
        k=parents[k]
    return p


class PolicyStream(stream12.Run):
    def prefill(self,seqs,lim):
        p=trie(seqs)
        self.m.history=stream12.Shared(p,seqs,lim)
        self.m.conv=self.m.history.conv
        self.m.dist=p.dist
        z=self.forward(p.ids,p.ends)
        self.m.history.seal()
        self.m.dist=None
        return z,len(p.ids)


def train(m,rt,skill,rows):
    from run import model
    need(len(rows)==16 and len({r['case'] for r in rows})==16,'coverage')
    output=ROOT/skill
    output.mkdir()
    event('start-fit',skill=skill)
    start,adj=session.shared(m,rt,rows,output)
    del adj
    begin=NOW()
    lora=bp.LowRank(start,4,False)
    obj=cost.objective(m)
    trace=[]
    for epoch in (1,2,3):
        for batch in cost.order(rows,epoch,2):
            model.guard(32)
            tick=NOW()
            tree,target,n=cost.trace(batch)
            step=len(trace)
            r=lora.update(m,tree,lambda h:obj(h,target),step)
            session.stable(m,rt)
            r.update(epoch=epoch,step=step,n=n,ids=[z['case'] for z in batch],s=NOW()-tick,nodes=len(tree.ids))
            trace.append(r)
            event('update',skill=skill,**r)
    need(len(trace)==24,'exposures')
    seconds=NOW()-begin
    packet=session.write(output,'rank4',factor12.pack(lora))
    hooks=[factor12.unpack((output/'rank4.bin').read_bytes())]
    for k,pair in lora.current().items():
        need(all(t.equal(x.view(t.int32),y.view(t.int32)) for x,y in zip(pair,hooks[0][k],strict=True)),'factor parity')
    score=cost.fit_results(m,rows,hooks)
    report=dict(steps=trace,work=seconds,total_s=NOW()-begin,fit=score,packet=packet)
    ps.record(output/'rank4-fit.json',report)
    event('fit',skill=skill,loss=score['loss'],n=score['n'],hits=score['hits'],s=report['total_s'])


def generate(serve,rows,packets,tag):
    tick=NOW()
    batches=[]
    raw={}
    # Two disjoint groups of eight for AB. Each pays for its entire prefill once.
    for j in range(0,len(rows),8):
        active=dict(list(rows.items())[j:j+8])
        words,work=serve.generate(active,packets,LIMIT)
        need(not set(raw)&set(words),'lane collision')
        raw.update(words)
        batches.append(work)
    need(set(raw)==set(rows),'generation')
    summary=dict(arm=tag,seconds=NOW()-tick,batches=batches,outputs=pin(raw))
    ps.record(ROOT/(tag+'.private'),raw)
    ps.record(ROOT/(tag+'.json'),summary)
    event('generated',arm=tag,s=summary['seconds'],n=sum(v['emitted'] for v in batches))


def run():
    from run import model,root,initialize,tokenizer
    need(sys.argv[1:]==['--policies'] and t.get_num_threads()==6,'launch')
    need(digest((root/'tokenizer.json').read_bytes())==TK and
         digest((root/'manifest.json').read_bytes())==group_ops.PIN.hex(),'checkpoint')
    _,rows,requests,static=inputs(tokenizer)
    need(static==json.loads(Path('policies.json').read_bytes()),'request identity')
    need(not any('AB' in r['case'] for skill in rows for r in rows[skill]),'no joint training')
    old=json.loads(Path('languages-run/exit.json').read_bytes())
    touched=measure.keep(tokenizer)
    t.set_grad_enabled(False)
    begin=NOW()
    m=initialize()
    rt=session.setup(m,model,os.environ['LIFT'])
    serve=PolicyStream(m,model,rt)
    ready=NOW()
    full=session.stamp(m)
    need(full==old['anchor']['whole'] and rt.root==SITE,'reference')
    ref=serve.facts(touched)
    need(ref['sha']==old['original'],'replay')
    parity=serve.parity(touched)
    ps.record(ROOT/'opening.json',dict(load=ready-begin,setup=NOW()-begin,full=full,root=rt.root,
                torch=t.__version__,threads=t.get_num_threads(),facts=ref,parity=parity))
    event('open',s=NOW()-begin,logits=ref['sha'])
    for skill in ('A','B','AB'):
        for k,request in requests[skill].items():
            generate(serve,request,(),skill+'-'+k)
    # No reference or predictions from development are supplied to training.
    serve.release()
    for k in ('A','B'):
        train(m,rt,k,rows[k])
        gc.collect()
    event('training-complete',s=NOW()-begin)
    for combo in ('A','B','AB','BA'):
        session.stable(m,rt)
        start=NOW()
        active=[factor12.unpack((ROOT/k/'rank4.bin').read_bytes()) for k in combo]
        elapsed=NOW()-start
        fact=serve.facts(touched,active)
        parity=serve.parity(touched,active)
        ps.record(ROOT/('adapter-'+combo+'.json'),dict(arm=combo,load=elapsed,parity=parity,facts=fact,
            bytes=sum(x.nbytes for layer in active for pair in layer.values() for x in pair)))
        if len(combo)==1:generate(serve,requests[combo]['base'],active,combo+'-lora')
        generate(serve,requests['AB']['base'],active,'AB-lora-'+combo)
        serve.release()
        del active
    session.stable(m,rt)
    leave=serve.facts(touched)
    whole=session.stamp(m)
    need(full==whole and ref['sha']==leave['sha'] and group_ops.anchors(rt.matrices)==rt.root,'return')
    final=dict(root=rt.root,whole=whole,elapsed_s=NOW()-begin,facts=leave,peak=ps.peak())
    ps.record(ROOT/'closing.json',final)
    event('closed',s=final['elapsed_s'],logits=leave['sha'])


if __name__=='__main__':run()
