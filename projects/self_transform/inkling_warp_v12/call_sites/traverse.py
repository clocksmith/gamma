"""Expand only the full-loss VJP in the pinned token-role experiment."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import torch as t
import torch.nn.functional as F

import probe
from observations import Caps, SpectrumFile, collect, need, populations, singular

HERE=Path("call_sites")
bp, ls, rf, cost=probe.bp, probe.ls, probe.rf, probe.cost


class Traverse:
    def __init__(self,api,params,batches):
        self.api=api
        self.params=params
        self.batches=batches
        self.caps=Caps()
        self.acc={}
        self.count=0

    def add(self,grads,n):
        """The primary three matrices have a second accumulator in probe.analyze."""
        for key,g in grads.items():
            if key in self.acc:
                self.acc[key].add_(g,alpha=n/probe.TOTAL)
            elif key[0] in rf.SITES and key[1]=="o_proj":
                # The historical analyzer scales the first batch in place.
                self.acc[key]=g.clone().mul_(n/probe.TOTAL)
            else:
                self.acc[key]=g.mul_(n/probe.TOTAL)
        self.count+=n

    def batch(self,m,tree,y,roles,overlay,first):
        index=self.caps.batches
        need(first==(index==0),"order")
        weights=populations(tree,self.batches[index])
        att=m.attention
        par=[self.params[i,"o_proj"] for i in rf.SITES]
        need(all(p is att.layers[i] for i,p in zip(rf.SITES,par,strict=True)),"overlay site")
        need(all(p.grad is None and not p.requires_grad for p in self.params.values()),"dirty leaf")
        checks={}
        if first:att.taps=[]
        try:
            for p in self.params.values():p.requires_grad_(True)
            with t.enable_grad():
                h=self.caps.measured(self.api,weights,lambda:bp.features(m,tree,overlay))
            loss,hits,adj=cost.pass_vjp(h,m.d["lm_head.weight"],y)
            z=m.logits(h.detach())
            scores=F.cross_entropy(z,y,reduction="none")
            correct=z.argmax(1)==y
            need(abs(float(loss)-float(scores.mean()))<1.e-4 and hits==int(correct.sum()),"head agreement")
            del z
            mask=t.tensor([k in probe.SYN for k in roles],dtype=t.bool)[:,None]
            grads=dict(zip(self.params,t.autograd.grad(h,tuple(self.params.values()),
                           grad_outputs=adj,retain_graph=True),strict=True))
            whole={i:grads[i,"o_proj"] for i in rf.SITES}
            if first:checks["visits"]=bp.compare_taps(whole,att.taps)
            self.add(grads,len(y))
            del grads
            def partial(q,retain):
                values=t.autograd.grad(h,par,grad_outputs=q,retain_graph=retain)
                return dict(zip(rf.SITES,values,strict=True))
            syntax=partial(adj*mask,first)
            if first:
                content=partial(adj*(~mask),False)
                checks["closure"]={k:float((whole[k]-syntax[k]-content[k]).norm()/whole[k].norm()) for k in rf.SITES}
                need(max(checks["closure"].values())<1.e-4,"masked VJP")
            return whole,syntax,float(loss),scores.tolist(),correct.tolist(),checks
        finally:
            att.taps=None
            for p in self.params.values():p.requires_grad_(False)
            need(all(p.grad is None for p in self.params.values()),"unintended gradient")

    def publish(self,k):
        need(self.count==probe.TOTAL and self.caps.batches==32 and len(self.acc)==120,"gradient count")
        control=probe.read(probe.DIR/(k+".json"))["spectra"]
        out=SpectrumFile(HERE/(k+".csv.gz"))
        stats=[]
        started=time.perf_counter()
        for i,name in self.params:
            if name=="q_proj":self.api.guard(32)
            mat=self.acc.pop((i,name))
            data,values=singular(mat)
            del mat
            if name=="o_proj" and i in rf.SITES:
                need(data["gradient_sha"]==control[str(i)]["energy"]["whole"]["sha"],"role accumulator mismatch")
            out.write(k,i,name,values)
            stats.append(dict(layer=i,site=name,**data))
            if name=="mlp.gate":
                ls.event("spectrum",arm=k,layer=i,elapsed=time.perf_counter()-started)
        sha=out.close()
        ls.ps.record(HERE/(k+".json"),dict(state=k,matrices=stats,sha=sha,visits=self.caps.report(),
            batches=self.caps.batches,seconds=time.perf_counter()-started))


def main():
    from run import initialize,model,tokenizer
    t.set_grad_enabled(False)
    need(sys.argv[1:]==["--frozen"] and t.get_num_threads()==6 and (probe.BASE/"closing.json").exists(),"frozen outputs")
    train,table,meta=probe.split("slot_calls/slot-inputs.json",tokenizer)
    need(meta==probe.read(probe.DIR/"splits.json") and meta["fit"]==probe.read(probe.BASE/"initial.json")["fit"],"membership")
    schedule=probe.read("slot_calls/schedule.json")["fit"]["0"]
    batches=list(cost.order(train,0,8))
    m=initialize()
    rt=ls.setup(m,model,os.environ["LIFT"])
    initial=ls.stamp(m)
    need(initial==probe.read(probe.BASE/"opening.json")["whole"],"base checkpoint")
    need(m.block.__func__.__globals__ is vars(model),"cap instrumentation scope")
    original=probe.pass_one
    for k in probe.TAGS:
        observer=Traverse(model,collect(m),batches)
        try:
            probe.pass_one=observer.batch
            probe.analyze(m,rt,model,k,train,schedule,table,meta)
        finally:probe.pass_one=original
        ls.stable(m,rt)
        need(ls.gqa.anchors(rt.matrices)==rt.root,"site parity")
        observer.publish(k)
        del observer
    need(ls.stamp(m)==initial,"full checkpoint")
    ls.event("closed",whole=initial)


if __name__=="__main__":main()
