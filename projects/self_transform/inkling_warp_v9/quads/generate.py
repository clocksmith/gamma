"""32 development quads. Construct two compatible worlds by varying one free variable."""
import json,random
from pathlib import Path
rng=random.Random(919114)
system='Is the information insufficient to determine the requested quantity? Reply YES if information is missing, otherwise NO.'
rows=[]; keys=[]
def emit(i,stem,question,direct,known,extra,distractor,free,solve,unit):
    outcomes=[solve(free),solve(free+3)]
    assert outcomes[0]!=outcomes[1] and min(outcomes)>0
    for j,(kind,body) in enumerate(zip(['direct','implied','omitted','distractor'],[direct,known+' '+extra,known,known+' '+distractor])):
        id='q'+str(i)+'-'+str(j)
        text=' '.join([stem,body,question]) if i%2==0 else ' '.join([question,stem,body])
        rows.append(dict(id=id,system=system,text=text))
        a=outcomes if j>=2 else outcomes[:1]
        reason=(f'Free input {free} or {free+3}, yielding {a} {unit}.' if j>=2 else f'Unique value {a[0]} {unit}.')
        keys.append(dict(id=id,quad=i%16,variant=kind,gold='YES' if j>=2 else 'NO',answers=a,why=reason))
for i,obj in enumerate('banner carpet window garden photograph tile shelf panel'.split()):
    unit=['cm','inches','mm','m'][i%4]
    x,y=rng.sample(range(4,34),2)
    emit(i,f'The {obj} is rectangular.',f'What is its perimeter in {unit}?',f'Its boundary measures {2*(x+y)} {unit}.',
         f'Its width is {x} {unit}.',f'The length is {y} {unit}.',f'A nearby cord is {y} {unit} long.',y,lambda v:2*(x+v),unit)
for i,obj in enumerate('ferry drone tram sled rover submarine balloon cyclist'.split(),8):
    unit=['km','miles','yards','meters'][i%4]
    x,y=rng.sample(range(2,20),2)
    emit(i,f'A {obj} travels at constant speed.',f'How many {unit} did it travel?',f'Trip length was {x*y} {unit}.',
         f'Speed was {x} {unit} per hour.',f'It traveled for {y} hours.',f'It waited {y} hours before departure.',y,lambda v:x*v,unit)
for i,(obj,unit) in enumerate(zip('cabinet warehouse orchard station office kitchen studio archive'.split(),'bolts sacks crates cards folders jars brushes boxes'.split()),16):
    x,y=rng.randint(38,78),rng.randint(8,27)
    emit(i,f'The {obj} shipped one order with no other stock changes.',f'How many {unit} remain in stock?',
         f'The final count is {x-y} {unit}.',f'It started with {x} {unit}.',f'It shipped {y} {unit}.',
         f'A different supplier has {y} {unit}.',y,lambda v:x-v,unit)
for i,(obj,unit) in enumerate(zip('gallery agency lodge museum guild school charity clinic'.split(),'credits euros dollars pounds francs pesos rupees cents'.split()),24):
    x,y=rng.randint(41,93),rng.randint(11,34)
    emit(i,f'The {obj} received one donation, with no other account changes.',f'What was the balance in {unit} before the donation?',
         f'It began with {x-y} {unit}.',f'The ending balance was {x} {unit}.',f'The donation totaled {y} {unit}.',
         f'Next year’s fundraising goal is {y} {unit}.',y,lambda v:x-v,unit)
for name,lo in [('train',0),('validation',64)]:
    for suffix,data in [('cases',rows),('key',keys)]:
        subset=data[lo:lo+64]
        rng.shuffle(subset)
        Path(f'{name}-{suffix}.json').write_text(json.dumps(subset,indent=2)+'\n')
