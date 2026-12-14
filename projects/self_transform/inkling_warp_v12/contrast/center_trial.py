"""Exact same CL12 trial, changing only the target and the admission receipt."""
from pathlib import Path
import sys
import trial12
import live12 as ll
from source12 import need,pin
from judge_service import judge
from judge_center import compare
from center12 import criterion,supervised,OLD,IDENTITY


def run(groups,folder):
    need(groups and list(dict.fromkeys(groups))==groups and set(groups)<=set(trial12.GROUPS),'groups')
    new=Path('centered')
    result=compare(OLD,new,'.')
    need(result==ll.load('contrast-verdict.json') and result['fit'],'target decision')
    teacher=judge(new,'.')
    need(pin(teacher)==result['result'],'new control')
    passed=result['admitted']
    need(bool(passed) and passed==teacher['admitted'],'no centered eligibility')
    s=ll.Session(folder,compare=new)
    ll.record(s.out/'enrollment.json',dict(admitted=passed,groups=groups,
              decision=pin(teacher),objective=IDENTITY,branch=pin(result)))
    primal={}
    targets={}
    original=ll.train_loss
    def select(lm,task):return targets[task](lm,task)
    ll.train_loss=select
    try:
        for task in passed:
            own=s.data[task]
            prior=ll.load(new/'base.json')[task]
            fields,ref=supervised(own,task,prior)
            targets[task]=criterion(task,fields)
            start,adj,meta=ll.initials(s.m,own,task)
            meta['target']=ref
            before=ll.load(new/(task+'-initial.json'))
            for k in ('initial','taps','energy','sha','target'):
                need(pin(meta[k])==pin(before[k]),'changed gradient '+k)
            primal[task]=start,adj
            ll.record(s.out/(task+'-initial.json'),meta)
        for tag in groups:trial12.Group(s,tag,passed).run(primal)
        s.finish()
    finally:ll.train_loss=original


if __name__=='__main__':
    need(len(sys.argv)>=3,'use DIRECTORY GROUP...')
    run(sys.argv[2:],Path(sys.argv[1]))
