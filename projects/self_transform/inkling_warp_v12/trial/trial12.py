"""Run the declared paired programs in one ordinary Inkling CPU session."""
from __future__ import annotations
import gc, os, sys, json
from pathlib import Path
from time import perf_counter as clock
from dataclasses import replace
import torch as t

import backprop as bp
import program12 as cl
from derivative import Schema
from live12 import Session,load,message,record,packet,initials,optimize
from source12 import TASKS,need,pin,digest
from judge_service import judge

GROUPS={'split':(1,1),'adjacent':(0,1),'heads':(2,1),'tied':(1,0)}
ORDER=(0,3,4,1,2)
CHECKS={0:(),3:('noturn','nowaves','signs'),4:(),1:('noturn','noshift'),2:('nox','noy')}


def knock(raw,test):
    steps=[]
    for q in cl.decode(raw):
        need(test in CHECKS[q.mode],'unexpected ablation')
        a=bytearray(q.factors)
        for j,value in enumerate(a):
            if test=='signs':
                mask=cl.sha(f'IW12/sign/{q.site}/{j}'.encode())[0]
                need(value!=128,'ambiguous sign')
                if mask&1:a[j]=(-value)%256
            elif j%5 in dict(noturn=(0,),nowaves=(1,2),noshift=(3,4),nox=(1,),noy=(2,))[test]:
                a[j]=0
        steps.append(replace(q,factors=bytes(a)))
    return cl.encode(steps)


def describe(raw):
    values=[]
    for step in cl.decode(raw):
        rows=step.rows
        v=step.factors
        nonzero=lambda x:sum(c!=0 for c in x)
        values.append(dict(site=step.site,axis=step.axis,mode=step.mode,layout=step.layout,
                shift=step.shift,active_rows=nonzero(rows),
                nonzero=[nonzero(v[j::5]) for j in range(5)]))
    return values


class Group:
    def __init__(self,sess,group,available):
        self.group=group
        self.s=sess
        self.axis,self.layout=GROUPS[group]
        self.out=sess.out/group
        self.out.mkdir()
        self.s.out=self.out
        self.allowed=available
        self.switches=[]

    def fit(self,mode,task,primal):
        s=self.s
        name=cl.KINDS[mode]+'-'+task
        tick=clock()
        start,adj=primal[task]
        schemas={i:Schema(i,self.axis,mode,2,self.layout) for i in bp.SITES}
        trainer=bp.Lifting(s.m,start,schemas)
        trainer.start(s.m,adj)
        initial=clock()-tick
        fit=optimize(s.m,s.rt,s.data[task],task,name,trainer,True)
        raw=trainer.packet()
        need(len(raw)==(30012 if self.layout else 492),'size')
        fit.update(packet=packet(self.out,name,raw),description=describe(raw),
                   seed=trainer.start_check,initial_s=initial,total_s=clock()-tick)
        record(self.out/(name+'-fit.json'),fit)
        message('sealed',group=self.group,arm=name,**fit['packet'])
        del trainer
        gc.collect()
        return raw

    def move(self,symbol,raw):
        rt=self.s.rt
        src=rt.sha
        meta=rt.move(raw)
        self.switches.append(dict(name=symbol,source=src,inputs=[digest(x) for x in raw],**meta))
        return meta['states']

    def probe(self,name,raw,task=None):
        sha=self.move(name,raw)
        scores=self.s.test(name,task=task)
        need(sha==scores['sha'],'wrong state')
        return sha,scores['dev']['sha'],scores['retention']['sha']

    def run(self,primal):
        for mode in ORDER:
            kind=cl.KINDS[mode]
            raw={k:self.fit(mode,k,primal) for k in self.allowed}
            signatures={}
            for task,encoded in raw.items():
                name=kind+'-'+task
                signatures[task]=self.probe(name,[encoded],task)
                self.move(name+'-return',[])
            if len(raw)==2:
                a,b=raw['channel'],raw['state']
                self.move(kind+'-first',[a])
                need(self.s.rt.sha==signatures['channel'][0],'repeat first')
                self.probe(kind+'-joint',[a,b])
                need(self.probe(kind+'-peel',[b])==signatures['state'],'out of order')
                self.move(kind+'-return',[])
                if mode==3:
                    self.probe(kind+'-reverse',[b,a])
                    self.move(kind+'-reverse-return',[])
            for task,encoded in raw.items():
                for off in CHECKS[mode]:
                    name=kind+'-'+task+'-'+off
                    self.probe(name,[knock(encoded,off)])
                    self.move(name+'-return',[])
            record(self.out/(kind+'-moves.json'),self.switches)
            self.switches.clear()
        message('group-complete',group=self.group)
        self.s.out=self.out.parent


def run(groups,folder):
    need(groups and list(dict.fromkeys(groups))==groups and set(groups)<=set(GROUPS),'groups')
    result=judge('trained','.')
    need(result==load('qualification.json'),'enrollment changed')
    passed=result['admitted']
    need(passed and set(passed)<=set(TASKS),'no eligible teacher')
    s=Session(folder,compare='trained')
    record(s.out/'enrollment.json',dict(admitted=passed,groups=groups,decision=pin(result)))
    primal={}
    for task in passed:
        start,adj,meta=initials(s.m,s.data[task],task)
        before=load('trained/'+task+'-initial.json')
        # This run shares no training instances or parameters across skills.
        for k in ('initial','taps','energy','sha'):
            need(pin(meta[k])==pin(before[k]),'changed gradient '+k)
        primal[task]=start,adj
        record(s.out/(task+'-initial.json'),meta)
    for tag in groups:Group(s,tag,passed).run(primal)
    s.finish()


if __name__=='__main__':
    need(len(sys.argv)>=3,'use DIRECTORY GROUP...')
    run(sys.argv[2:],Path(sys.argv[1]))
