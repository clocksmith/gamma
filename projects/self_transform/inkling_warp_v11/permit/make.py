"""Balanced opposing decisions for two distinct applicants in the very same narrative."""
from collections import Counter,defaultdict
from pathlib import Path
import json,random

rules={'S3':'Apply the rule separately to each applicant. Site, Finance and Safety each vote for or against entry. A pass or entry authorization counts as a grant. Flag an error if and only if the actual decision disagrees with the majority vote of the three inspectors. Flag an error?'}
names={'fit':[('Red','Blue'),('Blue','Red'),('West','East'),('East','West')],
       'val':[('North','South'),('South','North'),('Black','White'),('White','Black')]}
def correct(cell):
    assert len(cell)==4 and set(cell)<=set('01')
    return (cell[0]=='1') != (cell[1:].count('1')>=2)
def records():
    raw=Path(__file__).with_name('notes.txt').read_text().strip().split('\n---\n')
    rng=random.Random(4234401)
    rows=[]
    for split,text,n in zip(('fit','val'),raw,(24,16),strict=True):
        scenes=text.splitlines()
        assert len(scenes)==n
        choices={b:names[split]*(n//8) for b in (False,True)}
        for seq in choices.values():rng.shuffle(seq)
        counts=Counter()
        for i,line in enumerate(scenes):
            tag,body=line.split(' ',1)
            x,y=tag.split('/')
            assert body.index('@')<body.index('#')
            assert correct(x)!=correct(y) and sum(a!=b for a,b in zip(x,y))==1
            left,right=choices[correct(x)].pop()
            story=body.replace('@',left).replace('#',right)
            both=[(x,left),(y,right)]
            rng.shuffle(both)
            for j,(cell,name) in enumerate(both):
                label='YES' if correct(cell) else 'NO'
                counts[name,label]+=1
                rows.append(dict(id=f'S3-{split}-{i}-{j}',task='S3',split=split,pair=i,
                                 text=story+' Decide for '+name+'.',cell=cell,gold=label))
        assert not any(choices.values()) and len(counts)==8 and set(counts.values())=={n//4}
        cells=Counter(r['cell'] for r in rows if r['split']==split)
        assert len(cells)==16 and set(cells.values())=={n//8}
    assert len(set(r['text'] for r in rows))==80
    return rows
if __name__=='__main__':print(json.dumps(records(),indent=2))
