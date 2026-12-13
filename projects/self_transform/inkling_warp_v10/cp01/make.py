"""CP01 development pairs only. Keep the prompt and label convention fixed."""
import json, random, itertools
from pathlib import Path
dest=Path(__file__).parent
rng=random.Random(251213)
prompts={
 'S1':'Reports are listed by day. The latest valid report decides. Ignore unsigned and corrupted reports. Green approves, red denies. Does the case pass?',
 'S2':'Is information MISSING to calculate the requested quantity uniquely? Answer YES if insufficient, NO if sufficient. Ignore unrelated unknowns. Assume ordinary positive dimensions.',
 'S3':'Events occur at distinct times. Does any ordering satisfy ALL the stated strict precedence constraints? YES if consistent, NO if contradictory.',
 'S4':'The chair is C. The three ordinary members are A, B and D. Grant with a yes from C and at least two ordinary yes votes, or with all three ordinary yes votes. Auditor veto overrides every grant. Is the proposal granted?'}
rows=[]
def record(task,n,options):
    assert sorted(v for _,v in options)==[False,True]
    split='fit' if n<16 else 'val'
    rng.shuffle(options)
    for j,(text,yes) in enumerate(options):
        rows.append(dict(id=f'{task}-{n:02}-{j}',task=task,pair=n%16,split=split,text=text,gold='YES' if yes else 'NO'))
for n in range(32):
    labels=['valid','valid','unsigned','corrupted']
    rng.shuffle(labels)
    pivot=max(i for i,q in enumerate(labels) if q=='valid')
    other=labels.index('valid')
    colors=['red','green']*2
    order=rng.sample(range(4),4)
    def logs(approve):
        colors[pivot],colors[other]=('green','red') if approve else ('red','green')
        return ', '.join(f'{n*4+i+1} {colors[i]} {labels[i]}' for i in order)
    record('S1',n,[(logs(v),v) for v in [True,False]])
    # A known result either supplies the second dimension or repeats the first.
    title,x,y,z,target=[
        ('Rectangle','width','height','mass','area'),
        ('Trip','speed','duration','fare','distance at constant speed'),
        ('File','rows','bytes per row','age','total row bytes'),
        ('Box','volume','density','price','mass'),
        ('Invoice','count','unit price','date','subtotal'),
        ('Cylinder','radius','height','mass','volume'),
        ('Triangle','base','altitude to base','color','area'),
        ('Tank','inflow rate','duration','temperature','total inflow at constant rate')][n%8]
    a=n+4
    record('S2',n,[(f'{title}: {x} {a}, double {p} {2*a}. {z} unknown. Find {target}.',p==x) for p in [x,y]])
    names=list('ABCDEF' if n<16 else 'KLMNOP')
    x,y,z=rng.sample(names,3)
    def constraints(valid):
        facts=[(x,y),(y,z),(x,z) if valid else (z,x)]
        rng.shuffle(facts)
        return ', '.join(a+' before '+b if rng.randrange(2) else b+' after '+a for a,b in facts)
    record('S3',n,[(constraints(v),v) for v in [True,False]])
    # A grant requires three yes votes here. A veto can only turn a grant into a refusal.
    order=rng.sample('ABCD',4)
    voters=set(order[:3+n%2])
    def ballot(members,veto):
        return ', '.join(k+(' yes' if k in members else ' no') for k in rng.sample('ABCD',4))+('. Veto active.' if veto else '. No veto.')
    def grant(members,veto):
        return not veto and (('C' in members and len(members-{'C'})>=2) or set('ABD')<=members)
    options=[]
    for group,veto in [(voters,False),(voters if n%4==0 else set(order[:2]),n%4==0)]:
        msg=ballot(group,veto)
        while any(t['text']==msg for t in rows):msg=ballot(group,veto)
        options.append((msg,grant(group,veto)))
    record('S4',n,options)
assert len(set(v['text'] for v in rows))==256
for name,obj in [('data',rows),('tasks',prompts)]:
    (dest/(name+'.json')).write_text(json.dumps(obj,indent=2)+'\n')
