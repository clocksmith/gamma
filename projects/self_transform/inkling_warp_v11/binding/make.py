"""Build adjacent records with the same report but a different final subject."""
from collections import Counter
import json, random
from pathlib import Path

root=Path(__file__).parent
rules={
'S1':'The automatic check and the human inspection each judge the same item as sound or faulty. Send it for audit only if they disagree. If both pass it or both find a fault, do not send it. Send for audit?',
'S2':'Count four types of consequences, once each: a person injured, service interrupted, a record lost, a physical object damaged. Only count what the report establishes. Route to Tier Two if and only if exactly two types occurred. Route to Tier Two?',
'S3':'Deny access by default. A verified credential allows access. A temporary hold on it denies access again, unless both custodians countersign the exception, which restores permission. Allow access?',
'S4':'The starting state is inactive. Each adopted amendment switches the state between active and inactive. Drafts that never took effect do nothing. Is the final state active?'}
def yes(task,cell):
    if task=='S1':
        assert len(cell)==2 and set(cell)<=set('01')
        return cell[0]!=cell[1]
    if task=='S2':
        assert len(cell)==4 and set(cell)<=set('01')
        return cell.count('1')==2
    if task=='S3':
        assert cell in ('0','1','2','3')
        return cell in ('1','3')
    assert 2<=len(cell)<=4 and set(cell)<=set('01')
    return cell.count('1')%2==1

rules={k:'Apply the rule separately to each subject. ' + rule for k,rule in rules.items()}
names={'fit': [('Red','Blue'),('Blue','Red'),('West','East'),('East','West')],
       'val': [('North','South'),('South','North'),('Black','White'),('White','Black')]}

def render():
    rows=[]
    rng=random.Random(1120338)
    for task in rules:
        sections=(root/'prose'/(task+'.txt')).read_text().strip().split('\n---\n')
        assert len(sections)==2
        for split,s,n in zip(['fit','val'],sections,[24,16]):
            lines=s.splitlines()
            assert len(lines)==n
            counts=Counter()
            labels=Counter()
            schedule={}
            for first in [True,False]:
                schedule[first]=names[split]*(n//8)
                rng.shuffle(schedule[first])
            for i,line in enumerate(lines):
                meta,prose=line.split(' ',1)
                a,b=meta.split('/')
                assert yes(task,a)!=yes(task,b)
                assert 0<=prose.index('@')<prose.index('#')
                if task in ('S1','S4'):assert len(a)==len(b) and sum(x!=y for x,y in zip(a,b))==1
                if task=='S3':assert abs(int(a)-int(b))==1
                left,right=schedule[yes(task,a)].pop()
                body=prose.replace('@',left).replace('#',right)
                variants=[(a,left),(b,right)]
                rng.shuffle(variants)
                for j,(code,name) in enumerate(variants):
                    target='YES' if yes(task,code) else 'NO'
                    labels[name,target]+=1
                    text=body+' Decide for '+name+'.'
                    rows.append(dict(task=task,split=split,pair=i,id=f'{task}-{split}-{i}-{j}',text=text,cell=code,gold=target))
                    counts[code if task!='S2' else str(code.count('1'))]+=1
            assert not any(schedule.values()) and set(labels.values())=={n//4}
            if task=='S1':assert len(counts)==4 and len(set(counts.values()))==1
            if task=='S2':assert set(counts)==set('01234')
            if task=='S3':assert set(counts)==set('0123')
            if task=='S4':assert {len(c) for c in counts}=={2,3,4}
    assert len({r['text'] for r in rows})==len(rows)==320
    print(json.dumps(rows,ensure_ascii=False,indent=2))
if __name__=='__main__':render()
